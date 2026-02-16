import traceback
try:
    import app
    print('imported app successfully')
except Exception:
    traceback.print_exc()
