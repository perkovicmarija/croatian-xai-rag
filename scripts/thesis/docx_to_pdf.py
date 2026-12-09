"""Convert Word drafts to PDF with LibreOffice, after updating the table of contents and fields
(a plain `soffice --convert-to pdf` leaves the TOC empty). Preview only: the PDF/A for
submission is made in Word (thesis/word_format.md); fonts are replaced by their metric
equivalents (Liberation Serif / Sans for Times New Roman / Arial).

Runs inside the LibreOffice container ($WORK/containers/libreoffice.sif, linuxserver/libreoffice,
pulled 9 Dec 2026), started by scripts/thesis/build_docx.py --pdf, or directly:

    apptainer exec -B /lustre $WORK/containers/libreoffice.sif \
        python3 scripts/thesis/docx_to_pdf.py thesis/build/thesis_en.docx ...
"""

import os
import subprocess
import sys
import tempfile
import time

import uno
from com.sun.star.beans import PropertyValue


def prop(name, value):
    p = PropertyValue()
    p.Name, p.Value = name, value
    return p


def main(paths):
    profile = tempfile.mkdtemp(prefix="lo_profile_")
    port = 2002 + os.getpid() % 1000
    proc = subprocess.Popen(
        ["soffice", "--headless", "--norestore", "--nologo",
         f"-env:UserInstallation=file://{profile}",
         f"--accept=socket,host=127.0.0.1,port={port};urp;"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        local = uno.getComponentContext()
        resolver = local.ServiceManager.createInstanceWithContext(
            "com.sun.star.bridge.UnoUrlResolver", local)
        for _ in range(60):
            try:
                ctx = resolver.resolve(
                    f"uno:socket,host=127.0.0.1,port={port};urp;StarOffice.ComponentContext")
                break
            except Exception:  # noqa: BLE001 - office still starting
                time.sleep(1)
        else:
            sys.exit("LibreOffice did not start")
        desktop = ctx.ServiceManager.createInstanceWithContext("com.sun.star.frame.Desktop", ctx)
        for path in paths:
            url = uno.systemPathToFileUrl(os.path.abspath(path))
            doc = desktop.loadComponentFromURL(url, "_blank", 0, (prop("Hidden", True),))
            doc.getTextFields().refresh()
            idx = doc.getDocumentIndexes()
            for _ in range(2):  # second pass: page numbers after the TOC has its final length
                for i in range(idx.getCount()):
                    idx.getByIndex(i).update()
            out = os.path.splitext(os.path.abspath(path))[0] + ".pdf"
            doc.storeToURL(uno.systemPathToFileUrl(out),
                           (prop("FilterName", "writer_pdf_Export"),))
            doc.close(True)
            print(out)
        try:
            desktop.terminate()
        except Exception:  # noqa: BLE001 - the bridge closes while terminating
            pass
    finally:
        try:
            proc.wait(timeout=20)
        except subprocess.TimeoutExpired:
            proc.kill()
            subprocess.run(["pkill", "-f", profile], check=False)


if __name__ == "__main__":
    main(sys.argv[1:])
