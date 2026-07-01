from __future__ import annotations

import argparse
import time
from pathlib import Path

import pythoncom
import win32com.client as win32


def set_visible(hwp, visible: bool) -> None:
    try:
        hwp.XHwpWindows.Item(0).Visible = visible
    except Exception:
        return


def register_security_module(hwp) -> str:
    for module_name in ("FilePathCheckerModule", "SecurityModule"):
        try:
            if hwp.RegisterModule("FilePathCheckDLL", module_name):
                return module_name
        except Exception:
            continue
    return ""


def export_pdf(input_path: Path, output_path: Path, visible: bool) -> None:
    pythoncom.CoInitialize()
    hwp = None
    try:
        try:
            hwp = win32.gencache.EnsureDispatch("HWPFrame.HwpObject")
        except Exception:
            hwp = win32.Dispatch("HWPFrame.HwpObject")

        set_visible(hwp, visible)
        module_name = register_security_module(hwp)
        print(f"security_module={module_name or 'unregistered'}")

        opened = hwp.Open(str(input_path), "", "versionwarning:false")
        print(f"open={opened}")

        hwp.HAction.GetDefault("FileSaveAsPdf", hwp.HParameterSet.HFileOpenSave.HSet)
        hwp.HParameterSet.HFileOpenSave.filename = str(output_path)
        hwp.HParameterSet.HFileOpenSave.Format = "PDF"
        saved = hwp.HAction.Execute("FileSaveAsPdf", hwp.HParameterSet.HFileOpenSave.HSet)
        print(f"save_pdf={saved}")
    finally:
        if hwp is not None:
            try:
                hwp.Quit()
            except Exception:
                pass
        time.sleep(0.5)
        pythoncom.CoUninitialize()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("-o", "--output", type=Path)
    parser.add_argument("--visible", action="store_true")
    args = parser.parse_args()

    input_path = args.input.resolve()
    output_path = (args.output or input_path.with_suffix(".pdf")).resolve()
    export_pdf(input_path, output_path, args.visible)
    print(output_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
