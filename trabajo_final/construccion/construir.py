import re, json, sys
import nbformat as nbf
import pandas as pd
RAIZ = __import__("pathlib").Path(__file__).resolve().parents[1].as_posix()
g = {}
src = ""
for f in ("parte1.py", "parte2.py", "parte3.py", "parte4.py", "parte5.py"):
    try: src += open(f, encoding="utf-8").read().replace("CELDAS = []\ndef M(t): CELDAS.append((\"md\", t.strip(\"\\n\")))\ndef C(t): CELDAS.append((\"code\", t.strip(\"\\n\")))\n", "") + "\n"
    except FileNotFoundError: pass
pre = 'CELDAS = []\ndef M(t): CELDAS.append(("md", t.strip("\\n")))\ndef C(t): CELDAS.append(("code", t.strip("\\n")))\n'
exec(pre + src, g)
cel = g["CELDAS"]
arreglos = [("(sección 1.4), incluido un experimento de escalamiento", "(secciones 1.6 y 8), incluido un experimento de escalamiento"),
            ("que la sección 5.2 aborda desde la capacidad predictiva", "que la sección 4.4 aborda desde la capacidad predictiva"),
            ("Un análisis de sensibilidad posterior (sección 5.3)", "Un análisis de sensibilidad posterior (sección 6.3)"),
            ("La sección 5.3 comprueba", "La sección 6.3 comprueba")]
for i, (t, s) in enumerate(cel):
    for a, b in arreglos: s = s.replace(a, b)
    cel[i] = (t, s)
nb = nbf.v4.new_notebook()
nb["cells"] = [nbf.v4.new_markdown_cell(s) if t == "md" else nbf.v4.new_code_cell(s) for t, s in cel]
nb["metadata"] = {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}, "language_info": {"name": "python"}}
nbf.write(nb, RAIZ + "/trabajo_final.ipynb")
print("celdas:", len(cel), "| código:", sum(1 for t, _ in cel if t == "code"))
