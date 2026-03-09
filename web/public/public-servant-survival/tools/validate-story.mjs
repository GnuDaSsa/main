import fs from "node:fs";
import path from "node:path";

const LEGACY_CONDITION_KEYS = new Set([
  "staminaGte",
  "staminaLte",
  "mentalGte",
  "mentalLte",
  "trustGte",
  "trustLte"
]);

function parseJsonWithBom(filePath) {
  const raw = fs.readFileSync(filePath, "utf8");
  const text = raw.charCodeAt(0) === 0xfeff ? raw.slice(1) : raw;
  return JSON.parse(text);
}

function validateComparatorRule(rule) {
  if (typeof rule === "number") return true;
  if (!rule || typeof rule !== "object") return false;
  const allowed = new Set(["eq", "neq", "gt", "gte", "lt", "lte"]);
  return Object.keys(rule).every((key) => allowed.has(key) && typeof rule[key] === "number");
}

function validateConditionSyntax(condition) {
  if (!condition || typeof condition !== "object") return true;
  if (Array.isArray(condition.and) && !condition.and.every(validateConditionSyntax)) return false;
  if (Array.isArray(condition.or) && !condition.or.every(validateConditionSyntax)) return false;
  if (condition.not && !validateConditionSyntax(condition.not)) return false;

  if (condition.stats && typeof condition.stats === "object") {
    if (!Object.values(condition.stats).every(validateComparatorRule)) return false;
  }
  if (condition.turn && !validateComparatorRule(condition.turn)) return false;

  const arrays = ["flagsAll", "flagsAny", "flagsNone", "itemsAll", "itemsAny", "itemsNone"];
  for (const key of arrays) {
    if (condition[key] !== undefined) {
      if (!Array.isArray(condition[key])) return false;
      const ok = condition[key].every((v) => typeof v === "string" && v.trim());
      if (!ok) return false;
    }
  }

  const known = new Set([
    "and",
    "or",
    "not",
    "stats",
    "turn",
    "flagsAll",
    "flagsAny",
    "flagsNone",
    "itemsAll",
    "itemsAny",
    "itemsNone"
  ]);
  const unknown = Object.keys(condition).filter((key) => !known.has(key) && !LEGACY_CONDITION_KEYS.has(key));
  return unknown.length === 0;
}

function validateStoryDefinition(story) {
  const errors = [];
  if (!story || typeof story !== "object") {
    return ["story JSON이 객체가 아닙니다."];
  }
  if (!story.start || typeof story.start !== "string") {
    errors.push("start 값이 없거나 문자열이 아닙니다.");
  }
  if (!story.scenes || typeof story.scenes !== "object") {
    errors.push("scenes 객체가 없습니다.");
    return errors;
  }

  const sceneIds = new Set(Object.keys(story.scenes));
  const ensureNext = (nextId, context) => {
    if (nextId === "restart") return;
    if (!sceneIds.has(nextId)) {
      errors.push(`${context}: next '${nextId}'가 scenes에 없습니다.`);
    }
  };

  if (story.start && !sceneIds.has(story.start)) {
    errors.push(`start scene '${story.start}'가 scenes에 없습니다.`);
  }

  Object.entries(story.scenes).forEach(([sceneId, scene]) => {
    if (!scene || typeof scene !== "object") {
      errors.push(`scene '${sceneId}'가 객체가 아닙니다.`);
      return;
    }

    if (Array.isArray(scene.choices)) {
      scene.choices.forEach((choice, idx) => {
        if (!choice || typeof choice !== "object") {
          errors.push(`scene '${sceneId}' choice[${idx}]가 객체가 아닙니다.`);
          return;
        }
        if (typeof choice.next !== "string") {
          errors.push(`scene '${sceneId}' choice[${idx}]에 next가 없습니다.`);
          return;
        }
        ensureNext(choice.next, `scene '${sceneId}' choice[${idx}]`);
      });
    }

    if (scene.quiz) {
      if (!Array.isArray(scene.quiz.options) || scene.quiz.options.length < 2) {
        errors.push(`scene '${sceneId}' quiz options는 최소 2개여야 합니다.`);
      }
      if (typeof scene.quiz.answerIndex !== "number") {
        errors.push(`scene '${sceneId}' quiz answerIndex가 숫자가 아닙니다.`);
      } else if (!Array.isArray(scene.quiz.options) || scene.quiz.answerIndex < 0 || scene.quiz.answerIndex >= scene.quiz.options.length) {
        errors.push(`scene '${sceneId}' quiz answerIndex 범위가 잘못되었습니다.`);
      }
      if (typeof scene.next !== "string") {
        errors.push(`scene '${sceneId}' quiz scene은 next가 필요합니다.`);
      } else {
        ensureNext(scene.next, `scene '${sceneId}' quiz`);
      }
    }

    if (scene.logic?.type === "branch") {
      const branches = Array.isArray(scene.logic.branches) ? scene.logic.branches : [];
      if (branches.length === 0) {
        errors.push(`scene '${sceneId}' branch logic에 branches가 없습니다.`);
      }
      branches.forEach((branch, idx) => {
        if (!branch || typeof branch !== "object") {
          errors.push(`scene '${sceneId}' branch[${idx}]가 객체가 아닙니다.`);
          return;
        }
        if (!validateConditionSyntax(branch.if || {})) {
          errors.push(`scene '${sceneId}' branch[${idx}] 조건식 문법이 잘못되었습니다.`);
        }
        if (typeof branch.next !== "string") {
          errors.push(`scene '${sceneId}' branch[${idx}]에 next가 없습니다.`);
        } else {
          ensureNext(branch.next, `scene '${sceneId}' branch[${idx}]`);
        }
      });
      if (typeof scene.logic.defaultNext !== "string") {
        errors.push(`scene '${sceneId}' branch logic에 defaultNext가 없습니다.`);
      } else {
        ensureNext(scene.logic.defaultNext, `scene '${sceneId}' defaultNext`);
      }
    }
  });

  return errors;
}

const targetPath = process.argv[2]
  ? path.resolve(process.cwd(), process.argv[2])
  : path.resolve(process.cwd(), "src/story.json");

if (!fs.existsSync(targetPath)) {
  console.error(`[ERROR] story file not found: ${targetPath}`);
  process.exit(1);
}

let story;
try {
  story = parseJsonWithBom(targetPath);
} catch (err) {
  console.error(`[ERROR] JSON parse failed: ${err.message}`);
  process.exit(1);
}

const errors = validateStoryDefinition(story);
if (errors.length > 0) {
  console.error(`[ERROR] ${errors.length} issue(s) found`);
  errors.forEach((msg, idx) => console.error(`${idx + 1}. ${msg}`));
  process.exit(1);
}

console.log(`[OK] story schema is valid: ${targetPath}`);
