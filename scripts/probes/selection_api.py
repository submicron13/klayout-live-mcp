import pya, sys
print(pya.ObjectInstPath.__doc__, flush=True)
print([x for x in dir(pya.ObjectInstPath) if not x.startswith('_')], flush=True)
for args in ((), (0,), (pya.Shape(),)):
 try:
  x=pya.ObjectInstPath(*args); print('CTOR',args,type(x),flush=True)
 except Exception as e: print('ERR',args,type(e).__name__,str(e),flush=True)
sys.exit(0)
