import pya

app = pya.Application.instance()
print("HELLO", app.version())
app.quit()
