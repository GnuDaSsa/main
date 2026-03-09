const GAME_WIDTH = 960;
const GAME_HEIGHT = 540;
const DIALOG_HEIGHT = 180;
const CHOICE_START_Y = 410;
const SAVE_KEY_PREFIX = "pss-save-v1";

const LEGACY_CONDITION_KEYS = new Set([
  "staminaGte",
  "staminaLte",
  "mentalGte",
  "mentalLte",
  "trustGte",
  "trustLte"
]);

function backgroundKeyFromPath(path = "") {
  const normalized = String(path).trim().replace(/\\/g, "/");
  if (!normalized) return "bg__fallback";
  return `bg__${normalized.replace(/[^a-zA-Z0-9_-]+/g, "_")}`;
}

function collectBackgroundPaths(story) {
  if (!story?.scenes || typeof story.scenes !== "object") {
    return [];
  }

  const unique = new Set();
  Object.values(story.scenes).forEach((scene) => {
    if (typeof scene?.bg === "string" && scene.bg.trim()) {
      unique.add(scene.bg.trim());
    }
  });
  return [...unique];
}

function buildInitialState(story) {
  const stats = {};
  const initialStats = story.initialStats || {};
  Object.entries(initialStats).forEach(([key, value]) => {
    if (typeof value === "number") {
      stats[key] = value;
    }
  });

  const flags = {};
  if (Array.isArray(story.initialFlags)) {
    story.initialFlags.forEach((flag) => {
      if (typeof flag === "string" && flag.trim()) {
        flags[flag.trim()] = true;
      }
    });
  } else if (story.initialFlags && typeof story.initialFlags === "object") {
    Object.entries(story.initialFlags).forEach(([key, value]) => {
      if (typeof value === "boolean") {
        flags[key] = value;
      }
    });
  }

  const inventory = {};
  if (story.initialInventory && typeof story.initialInventory === "object") {
    Object.entries(story.initialInventory).forEach(([key, value]) => {
      if (typeof value === "number" && value > 0) {
        inventory[key] = Math.floor(value);
      }
    });
  }

  const turn = typeof story.initialTurn === "number" ? Math.max(0, Math.floor(story.initialTurn)) : 0;
  return { stats, flags, inventory, turn };
}

function checkComparator(value, rule) {
  if (typeof rule === "number") {
    return value === rule;
  }
  if (!rule || typeof rule !== "object") {
    return true;
  }
  if (typeof rule.eq === "number" && value !== rule.eq) return false;
  if (typeof rule.neq === "number" && value === rule.neq) return false;
  if (typeof rule.gt === "number" && !(value > rule.gt)) return false;
  if (typeof rule.gte === "number" && !(value >= rule.gte)) return false;
  if (typeof rule.lt === "number" && !(value < rule.lt)) return false;
  if (typeof rule.lte === "number" && !(value <= rule.lte)) return false;
  return true;
}

function validateComparatorRule(rule) {
  if (typeof rule === "number") {
    return true;
  }
  if (!rule || typeof rule !== "object") {
    return false;
  }
  const allowed = new Set(["eq", "neq", "gt", "gte", "lt", "lte"]);
  return Object.keys(rule).every((key) => allowed.has(key) && typeof rule[key] === "number");
}

function validateConditionSyntax(condition) {
  if (!condition || typeof condition !== "object") {
    return true;
  }

  if (Array.isArray(condition.and) && !condition.and.every(validateConditionSyntax)) return false;
  if (Array.isArray(condition.or) && !condition.or.every(validateConditionSyntax)) return false;
  if (condition.not && !validateConditionSyntax(condition.not)) return false;

  if (condition.stats && typeof condition.stats === "object") {
    const valid = Object.values(condition.stats).every(validateComparatorRule);
    if (!valid) return false;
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

  const unknownKeys = Object.keys(condition).filter(
    (key) =>
      ![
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
      ].includes(key) && !LEGACY_CONDITION_KEYS.has(key)
  );

  return unknownKeys.length === 0;
}

function validateStoryDefinition(story) {
  const errors = [];
  if (!story || typeof story !== "object") {
    return ["story.json이 객체 형태가 아닙니다."];
  }

  if (!story.start || typeof story.start !== "string") {
    errors.push("start 값이 없거나 문자열이 아닙니다.");
  }

  if (!story.scenes || typeof story.scenes !== "object") {
    errors.push("scenes 객체가 없습니다.");
    return errors;
  }

  const sceneIds = new Set(Object.keys(story.scenes));
  if (story.start && !sceneIds.has(story.start)) {
    errors.push(`start scene '${story.start}'가 scenes에 없습니다.`);
  }

  const ensureNext = (nextId, context) => {
    if (nextId === "restart") return;
    if (!sceneIds.has(nextId)) {
      errors.push(`${context}: next scene '${nextId}'를 찾을 수 없습니다.`);
    }
  };

  Object.entries(story.scenes).forEach(([sceneId, scene]) => {
    if (!scene || typeof scene !== "object") {
      errors.push(`scene '${sceneId}' 데이터가 객체가 아닙니다.`);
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
      const quiz = scene.quiz;
      if (!Array.isArray(quiz.options) || quiz.options.length < 2) {
        errors.push(`scene '${sceneId}' quiz options는 최소 2개여야 합니다.`);
      }
      if (typeof quiz.answerIndex !== "number") {
        errors.push(`scene '${sceneId}' quiz answerIndex가 숫자가 아닙니다.`);
      } else if (!Array.isArray(quiz.options) || quiz.answerIndex < 0 || quiz.answerIndex >= quiz.options.length) {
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

class SurvivalScene extends Phaser.Scene {
  constructor() {
    super("SurvivalScene");
    this.story = null;
    this.state = { stats: {}, flags: {}, inventory: {}, turn: 0 };
    this.initialState = { stats: {}, flags: {}, inventory: {}, turn: 0 };
    this.currentSceneId = null;
    this.choiceNodes = [];
    this.hudText = {};
    this.debugVisible = false;
    this.debugNodes = [];
    this.bg = null;
  }

  preload() {
    this.load.once("filecomplete-json-story", (_key, _type, data) => {
      const story = data || this.cache.json.get("story");
      collectBackgroundPaths(story).forEach((path) => {
        this.load.image(this.keyFromPath(path), path);
      });
    });
    this.load.json("story", "src/story.json");
  }

  create() {
    this.story = this.cache.json.get("story");
    if (!this.story || !this.story.scenes || !this.story.initialStats) {
      this.add.text(32, 40, "story.json 구조를 확인해주세요.", {
        font: "24px Arial",
        color: "#edf2f7",
        wordWrap: { width: GAME_WIDTH - 64 }
      });
      return;
    }

    const validationErrors = validateStoryDefinition(this.story);
    if (validationErrors.length > 0) {
      const lines = validationErrors.slice(0, 6).join("\n- ");
      this.add.text(32, 40, `story.json 검증 실패\n- ${lines}`, {
        font: "24px Arial",
        color: "#edf2f7",
        wordWrap: { width: GAME_WIDTH - 64 },
        lineSpacing: 10
      });
      return;
    }

    const initialBgPath = this.story.scenes?.[this.story.start]?.bg || collectBackgroundPaths(this.story)[0];
    this.bg = this.add.image(0, 0, this.keyFromPath(initialBgPath)).setOrigin(0, 0);
    this.fitBackground(this.bg);

    this.hudPanel = this.add.rectangle(20, 16, 300, 118, 0x0f1a24, 0.78).setOrigin(0, 0);
    this.hudBorder = this.add.rectangle(20, 16, 300, 118).setOrigin(0, 0).setStrokeStyle(2, 0x37546d, 1);

    this.hudText.stamina = this.add.text(34, 28, "", { font: "18px Arial", color: "#f4e285" });
    this.hudText.mental = this.add.text(34, 54, "", { font: "18px Arial", color: "#86efac" });
    this.hudText.trust = this.add.text(34, 80, "", { font: "18px Arial", color: "#93c5fd" });
    this.hudText.turn = this.add.text(34, 106, "", { font: "16px Arial", color: "#d8dee9" });

    this.dialogPanel = this.add.rectangle(0, GAME_HEIGHT - DIALOG_HEIGHT, GAME_WIDTH, DIALOG_HEIGHT, 0x101926, 0.92).setOrigin(0, 0);
    this.dialogBorder = this.add.rectangle(0, GAME_HEIGHT - DIALOG_HEIGHT, GAME_WIDTH, DIALOG_HEIGHT).setOrigin(0, 0).setStrokeStyle(2, 0x2f4b61, 1);

    this.sceneText = this.add.text(26, GAME_HEIGHT - DIALOG_HEIGHT + 18, "", {
      font: "24px Arial",
      color: "#edf2f7",
      wordWrap: { width: GAME_WIDTH - 52 },
      lineSpacing: 8
    });

    this.feedbackText = this.add.text(26, GAME_HEIGHT - 44, "", {
      font: "20px Arial",
      color: "#ffd166"
    });

    this.createControlButtons();
    this.createDebugPanel();

    this.initialState = buildInitialState(this.story);
    this.resetState();
    const loaded = this.loadGame("auto", { silent: true });
    this.goToScene(loaded ? this.currentSceneId : this.story.start);
  }

  cloneInitialState() {
    return {
      stats: { ...this.initialState.stats },
      flags: { ...this.initialState.flags },
      inventory: { ...this.initialState.inventory },
      turn: this.initialState.turn
    };
  }

  resetState() {
    this.state = this.cloneInitialState();
    this.clampAllStats();
    this.updateHud();
    this.updateDebugPanel();
  }

  clampAllStats() {
    Object.keys(this.state.stats).forEach((key) => {
      this.state.stats[key] = Phaser.Math.Clamp(this.state.stats[key], 0, 100);
    });
  }

  applyStatDelta(statName, delta) {
    if (typeof delta !== "number") return;
    if (typeof this.state.stats[statName] !== "number") {
      this.state.stats[statName] = 0;
    }
    this.state.stats[statName] += delta;
  }

  applyEffect(effect = {}, options = {}) {
    if (!effect || typeof effect !== "object") {
      return;
    }

    if (effect.reset === true) {
      this.resetState();
      return;
    }

    if (effect.stats && typeof effect.stats === "object") {
      Object.entries(effect.stats).forEach(([stat, delta]) => {
        this.applyStatDelta(stat, delta);
      });
    }

    const reservedKeys = new Set([
      "reset",
      "stats",
      "flags",
      "addFlags",
      "removeFlags",
      "items",
      "gainItems",
      "loseItems",
      "turn"
    ]);
    Object.entries(effect).forEach(([key, value]) => {
      if (reservedKeys.has(key)) return;
      this.applyStatDelta(key, value);
    });

    if (effect.flags && typeof effect.flags === "object") {
      Object.entries(effect.flags).forEach(([flag, value]) => {
        if (typeof value === "boolean") {
          this.state.flags[flag] = value;
        }
      });
    }
    if (Array.isArray(effect.addFlags)) {
      effect.addFlags.forEach((flag) => {
        if (typeof flag === "string" && flag.trim()) {
          this.state.flags[flag] = true;
        }
      });
    }
    if (Array.isArray(effect.removeFlags)) {
      effect.removeFlags.forEach((flag) => {
        if (typeof flag === "string" && flag.trim()) {
          delete this.state.flags[flag];
        }
      });
    }

    if (effect.items && typeof effect.items === "object") {
      Object.entries(effect.items).forEach(([item, delta]) => {
        if (typeof delta !== "number") return;
        const current = this.state.inventory[item] || 0;
        const next = current + Math.floor(delta);
        if (next > 0) this.state.inventory[item] = next;
        else delete this.state.inventory[item];
      });
    }
    if (Array.isArray(effect.gainItems)) {
      effect.gainItems.forEach((item) => {
        if (typeof item === "string" && item.trim()) {
          this.state.inventory[item] = (this.state.inventory[item] || 0) + 1;
        }
      });
    }
    if (Array.isArray(effect.loseItems)) {
      effect.loseItems.forEach((item) => {
        if (typeof item !== "string" || !item.trim()) return;
        const current = this.state.inventory[item] || 0;
        const next = current - 1;
        if (next > 0) this.state.inventory[item] = next;
        else delete this.state.inventory[item];
      });
    }

    if (typeof effect.turn === "number") {
      this.state.turn = Math.max(0, this.state.turn + Math.floor(effect.turn));
    } else if (options.countTurn === true) {
      this.state.turn += 1;
    }

    this.clampAllStats();
    this.updateHud();
    this.updateDebugPanel();
  }

  updateHud() {
    this.hudText.stamina.setText(`체력: ${this.state.stats.stamina ?? 0}`);
    this.hudText.mental.setText(`정신력: ${this.state.stats.mental ?? 0}`);
    this.hudText.trust.setText(`업무신뢰: ${this.state.stats.trust ?? 0}`);
    this.hudText.turn.setText(`턴: ${this.state.turn}`);
  }

  clearChoices() {
    this.choiceNodes.forEach((node) => node.destroy());
    this.choiceNodes = [];
  }

  goToScene(sceneId) {
    const targetId = sceneId === "restart" ? this.story.start : sceneId;
    const sceneData = this.story.scenes[targetId];
    this.currentSceneId = targetId;
    this.feedbackText.setText("");
    this.clearChoices();

    if (!sceneData) {
      this.sceneText.setText(`존재하지 않는 scene: ${targetId}`);
      return;
    }

    this.setBackground(sceneData.bg);

    if (sceneData.logic?.type === "branch") {
      const nextId = this.resolveBranch(sceneData.logic);
      this.time.delayedCall(180, () => this.goToScene(nextId));
      return;
    }

    if (sceneData.quiz) {
      this.renderQuiz(sceneData);
      return;
    }

    this.sceneText.setText(sceneData.text || "");
    this.renderChoices(sceneData.choices || []);
    this.updateDebugPanel();
    this.saveGame("auto", { silent: true });
  }

  resolveBranch(logic) {
    const branches = Array.isArray(logic.branches) ? logic.branches : [];
    for (const branch of branches) {
      if (this.matchCondition(branch.if || {})) {
        return branch.next;
      }
    }
    return logic.defaultNext;
  }

  compareStat(statName, rule) {
    const current = this.state.stats[statName] ?? 0;
    return checkComparator(current, rule);
  }

  matchCondition(condition) {
    if (!condition || typeof condition !== "object") {
      return true;
    }

    if (Array.isArray(condition.and)) {
      return condition.and.every((cond) => this.matchCondition(cond));
    }
    if (Array.isArray(condition.or)) {
      return condition.or.some((cond) => this.matchCondition(cond));
    }
    if (condition.not) {
      return !this.matchCondition(condition.not);
    }

    if (condition.stats && typeof condition.stats === "object") {
      const ok = Object.entries(condition.stats).every(([stat, rule]) => this.compareStat(stat, rule));
      if (!ok) return false;
    }

    if (condition.turn !== undefined && !checkComparator(this.state.turn, condition.turn)) {
      return false;
    }

    if (Array.isArray(condition.flagsAll)) {
      const ok = condition.flagsAll.every((flag) => this.state.flags[flag] === true);
      if (!ok) return false;
    }
    if (Array.isArray(condition.flagsAny)) {
      const ok = condition.flagsAny.some((flag) => this.state.flags[flag] === true);
      if (!ok) return false;
    }
    if (Array.isArray(condition.flagsNone)) {
      const ok = condition.flagsNone.every((flag) => this.state.flags[flag] !== true);
      if (!ok) return false;
    }

    if (Array.isArray(condition.itemsAll)) {
      const ok = condition.itemsAll.every((item) => (this.state.inventory[item] || 0) > 0);
      if (!ok) return false;
    }
    if (Array.isArray(condition.itemsAny)) {
      const ok = condition.itemsAny.some((item) => (this.state.inventory[item] || 0) > 0);
      if (!ok) return false;
    }
    if (Array.isArray(condition.itemsNone)) {
      const ok = condition.itemsNone.every((item) => (this.state.inventory[item] || 0) <= 0);
      if (!ok) return false;
    }

    if (condition.staminaGte !== undefined && !(this.state.stats.stamina >= condition.staminaGte)) return false;
    if (condition.staminaLte !== undefined && !(this.state.stats.stamina <= condition.staminaLte)) return false;
    if (condition.mentalGte !== undefined && !(this.state.stats.mental >= condition.mentalGte)) return false;
    if (condition.mentalLte !== undefined && !(this.state.stats.mental <= condition.mentalLte)) return false;
    if (condition.trustGte !== undefined && !(this.state.stats.trust >= condition.trustGte)) return false;
    if (condition.trustLte !== undefined && !(this.state.stats.trust <= condition.trustLte)) return false;

    return true;
  }

  renderChoices(choices) {
    const safeChoices = choices.slice(0, 3);
    safeChoices.forEach((choice, index) => {
      const y = CHOICE_START_Y + index * 44;
      const button = this.add.rectangle(24, y, GAME_WIDTH - 48, 36, 0x24384a, 0.95).setOrigin(0, 0);
      button.setStrokeStyle(2, 0x3f647f, 1);
      button.setInteractive({ useHandCursor: true });

      const label = this.add.text(40, y + 8, choice.label || "선택", {
        font: "20px Arial",
        color: "#f8fafc"
      });

      button.on("pointerover", () => button.setFillStyle(0x31506a, 1));
      button.on("pointerout", () => button.setFillStyle(0x24384a, 0.95));
      button.on("pointerdown", () => {
        this.applyEffect(choice.effect, { countTurn: true });
        this.goToScene(choice.next);
      });

      this.choiceNodes.push(button, label);
    });
  }

  renderQuiz(sceneData) {
    const quiz = sceneData.quiz;
    this.sceneText.setText(`퀴즈\n${quiz.question || ""}`);

    (quiz.options || []).forEach((option, index) => {
      const y = CHOICE_START_Y + index * 44;
      const button = this.add.rectangle(24, y, GAME_WIDTH - 48, 36, 0x49341b, 0.98).setOrigin(0, 0);
      button.setStrokeStyle(2, 0x8b6a3e, 1);
      button.setInteractive({ useHandCursor: true });

      const label = this.add.text(40, y + 8, option, {
        font: "20px Arial",
        color: "#fff7e1"
      });

      button.on("pointerover", () => button.setFillStyle(0x654824, 1));
      button.on("pointerout", () => button.setFillStyle(0x49341b, 0.98));
      button.on("pointerdown", () => {
        const isCorrect = index === quiz.answerIndex;
        this.applyEffect(isCorrect ? quiz.onCorrect : quiz.onWrong, { countTurn: true });
        this.feedbackText.setText(isCorrect ? "정답! 보고 라인이 미소를 짓습니다." : "오답! 팀장 메신저가 울립니다.");
        this.clearChoices();
        this.saveGame("auto", { silent: true });
        this.time.delayedCall(650, () => {
          this.goToScene(sceneData.next);
        });
      });

      this.choiceNodes.push(button, label);
    });
  }

  setBackground(path = "") {
    const key = this.keyFromPath(path);
    if (this.textures.exists(key)) {
      this.bg.setTexture(key);
      this.fitBackground(this.bg);
    }
  }

  keyFromPath(path) {
    return backgroundKeyFromPath(path);
  }

  fitBackground(img) {
    const sx = GAME_WIDTH / img.width;
    const sy = GAME_HEIGHT / img.height;
    const scale = Math.max(sx, sy);
    img.setScale(scale).setPosition(0, 0).setOrigin(0, 0);
  }

  createControlButtons() {
    const controls = [
      { label: "저장", x: 640, onClick: () => this.saveGame("slot1") },
      { label: "불러오기", x: 720, onClick: () => this.loadGame("slot1") },
      { label: "초기화", x: 830, onClick: () => this.resetProgress() },
      { label: "디버그", x: 910, onClick: () => this.toggleDebug() }
    ];

    controls.forEach((cfg) => this.makeControlButton(cfg.label, cfg.x, cfg.onClick));
  }

  makeControlButton(label, x, onClick) {
    const btn = this.add.rectangle(x, 20, 70, 28, 0x223646, 0.95).setOrigin(0.5, 0);
    btn.setStrokeStyle(1, 0x4d728f, 1);
    btn.setInteractive({ useHandCursor: true });
    const txt = this.add.text(x, 34, label, { font: "14px Arial", color: "#e6f1ff" }).setOrigin(0.5, 0.5);
    btn.on("pointerover", () => btn.setFillStyle(0x2f4b61, 1));
    btn.on("pointerout", () => btn.setFillStyle(0x223646, 0.95));
    btn.on("pointerdown", onClick);
  }

  saveKey(slot = "auto") {
    return `${SAVE_KEY_PREFIX}:${slot}`;
  }

  exportSnapshot() {
    return {
      version: 1,
      sceneId: this.currentSceneId,
      state: {
        stats: { ...this.state.stats },
        flags: { ...this.state.flags },
        inventory: { ...this.state.inventory },
        turn: this.state.turn
      },
      timestamp: new Date().toISOString()
    };
  }

  saveGame(slot = "auto", options = {}) {
    try {
      const key = this.saveKey(slot);
      const payload = JSON.stringify(this.exportSnapshot());
      localStorage.setItem(key, payload);
      if (!options.silent) {
        this.feedbackText.setText(`저장 완료 (${slot})`);
      }
      return true;
    } catch (err) {
      if (!options.silent) {
        this.feedbackText.setText("저장 실패");
      }
      return false;
    }
  }

  loadGame(slot = "auto", options = {}) {
    try {
      const key = this.saveKey(slot);
      const raw = localStorage.getItem(key);
      if (!raw) {
        if (!options.silent) {
          this.feedbackText.setText(`저장 데이터 없음 (${slot})`);
        }
        return false;
      }
      const data = JSON.parse(raw);
      if (!data || !data.sceneId || !data.state || !this.story.scenes[data.sceneId]) {
        if (!options.silent) {
          this.feedbackText.setText("저장 데이터 손상");
        }
        return false;
      }
      this.state = {
        stats: { ...(data.state.stats || {}) },
        flags: { ...(data.state.flags || {}) },
        inventory: { ...(data.state.inventory || {}) },
        turn: Math.max(0, Number.isFinite(data.state.turn) ? data.state.turn : 0)
      };
      this.clampAllStats();
      this.currentSceneId = data.sceneId;
      this.updateHud();
      this.updateDebugPanel();
      if (!options.silent) {
        this.feedbackText.setText(`불러오기 완료 (${slot})`);
        this.goToScene(data.sceneId);
      }
      return true;
    } catch (err) {
      if (!options.silent) {
        this.feedbackText.setText("불러오기 실패");
      }
      return false;
    }
  }

  resetProgress() {
    this.resetState();
    this.currentSceneId = this.story.start;
    this.saveGame("auto", { silent: true });
    this.feedbackText.setText("진행 초기화");
    this.goToScene(this.story.start);
  }

  createDebugPanel() {
    const panel = this.add.rectangle(GAME_WIDTH - 12, 56, 300, 138, 0x0b111a, 0.92).setOrigin(1, 0);
    panel.setStrokeStyle(1, 0x3d5b76, 1);
    const text = this.add.text(GAME_WIDTH - 302, 66, "", {
      font: "13px Consolas, monospace",
      color: "#9ec3e9",
      lineSpacing: 4,
      wordWrap: { width: 280 }
    });
    panel.setVisible(false);
    text.setVisible(false);
    this.debugNodes = [panel, text];
  }

  updateDebugPanel() {
    if (!this.debugNodes.length) return;
    const textNode = this.debugNodes[1];
    const flags = Object.keys(this.state.flags).filter((k) => this.state.flags[k]);
    const items = Object.entries(this.state.inventory)
      .filter(([, v]) => v > 0)
      .map(([k, v]) => `${k}x${v}`);
    const lines = [
      `[DEBUG] scene=${this.currentSceneId ?? "-"}`,
      `turn=${this.state.turn}`,
      `stats=${JSON.stringify(this.state.stats)}`,
      `flags=${flags.length ? flags.join(",") : "-"}`,
      `items=${items.length ? items.join(",") : "-"}`
    ];
    textNode.setText(lines.join("\n"));
  }

  toggleDebug() {
    this.debugVisible = !this.debugVisible;
    this.debugNodes.forEach((n) => n.setVisible(this.debugVisible));
    this.updateDebugPanel();
  }
}

new Phaser.Game({
  type: Phaser.AUTO,
  width: GAME_WIDTH,
  height: GAME_HEIGHT,
  parent: "game-wrap",
  scene: [SurvivalScene]
});
