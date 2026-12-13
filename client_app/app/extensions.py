from flask_session import Session
from flask_wtf.csrf import CSRFProtect


server_session = Session()
csrf = CSRFProtect()