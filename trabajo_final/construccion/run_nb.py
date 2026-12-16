import sys, time, nbformat
from nbclient import NotebookClient
from nbclient.exceptions import CellExecutionError
RAIZ = __import__("pathlib").Path(__file__).resolve().parents[1].as_posix()
nb = nbformat.read(RAIZ + "/trabajo_final.ipynb", as_version=4)
cl = NotebookClient(nb, timeout=1800, kernel_name="python3", resources={"metadata": {"path": RAIZ}}, allow_errors=False)
t0 = time.time()
try:
    cl.execute(); ok = True
except CellExecutionError as e:
    ok = False; print("ERROR EN CELDA:\n", str(e)[-3000:])
nbformat.write(nb, RAIZ + "/trabajo_final_ejecutado.ipynb")
print("OK" if ok else "FALLÓ", f"{time.time()-t0:.0f} s")
