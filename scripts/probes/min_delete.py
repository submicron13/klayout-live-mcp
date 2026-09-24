import sys,pya
app=pya.Application.instance(); mw=app.main_window(); cv=mw.create_layout(1); v=cv.view(); ly=cv.layout(); c=ly.create_cell('T'); li=ly.layer(1,0); cv.set_cell(c.cell_index()); sh=c.shapes(li).insert(pya.Box(0,0,1000,1000)); o=pya.ObjectInstPath(); o.cv_index=0;o.top=c.cell_index();o.source=c.cell_index();o.layer=li;o.shape=sh;v.object_selection=[o]
print('before',c.shapes(li).size(),o.layer,o.shape,sh, o.shape==sh,flush=True)
try: c.shapes(li).erase(o.shape); print('erase',c.shapes(li).size(),flush=True)
except Exception as e: print('ERR',type(e).__name__,str(e),flush=True)
app.quit();sys.exit(0)
