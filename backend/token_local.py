"""Emite un JWT para un dispositivo de prueba. No lo publiques ni lo subas a Git."""
from datetime import datetime, timedelta, timezone
import jwt
from main import AUDIENCE, ISSUER, SENSOR, signer
now=datetime.now(timezone.utc)
print(jwt.encode({'sub':SENSOR,'iss':ISSUER,'aud':AUDIENCE,'iat':now,
                  'exp':now+timedelta(hours=1),'scope':'lecturas:write'},signer(),algorithm='HS256'))
