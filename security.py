"""Loopback demo isolation; standard OIDC JWT validation for deployments."""
import os,uuid,logging
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
log=logging.getLogger('flowfiles')

class AccessMiddleware(BaseHTTPMiddleware):
    def __init__(self,app):
        super().__init__(app)
        self.mode=os.getenv('FLOW_MODE','demo')
        self.keys=None
        if self.mode not in ('demo','production'):raise RuntimeError('Invalid FLOW_MODE')
        if self.mode=='production':
            import jwt
            url=os.getenv('FLOW_OIDC_JWKS','')
            if not url.startswith('https://') or not os.getenv('FLOW_OIDC_ISSUER') or not os.getenv('FLOW_OIDC_AUDIENCE'):
                raise RuntimeError('Production requires an HTTPS OIDC issuer, JWKS and audience')
            self.keys=jwt.PyJWKClient(url,timeout=5)

    def authenticate(self,value,write):
        import jwt
        if not value.startswith('Bearer '):raise ValueError()
        token=value[7:]
        key=self.keys.get_signing_key_from_jwt(token).key
        claims=jwt.decode(token,key,algorithms=['RS256'],audience=os.environ['FLOW_OIDC_AUDIENCE'],issuer=os.environ['FLOW_OIDC_ISSUER'],options={'require':['exp','iss','aud','sub']})
        scopes=claims.get('scope','')
        if not isinstance(scopes,str) or 'flowfiles:read' not in scopes.split():raise ValueError()
        if write and 'flowfiles:write' not in scopes.split():return False
        return claims['sub']

    async def dispatch(self,request,call_next):
        rid=uuid.uuid4().hex
        if self.mode=='demo':
            host=request.url.hostname
            peer=request.client.host if request.client else ''
            if host not in ('127.0.0.1','localhost','::1') or peer not in ('127.0.0.1','::1'):
                return JSONResponse({'detail':'Demo access is limited to loopback','requestId':rid},403)
        elif request.url.path.startswith('/api/'):
            try:
                value=request.headers.get('authorization','')
                identity=await run_in_threadpool(self.authenticate,value,request.method not in ('GET','HEAD'))
                if not identity:
                    return JSONResponse({'detail':'Write access required','requestId':rid},403)
                from meeting_plans import principal
                principal.set(identity)
            except Exception:return JSONResponse({'detail':'Authentication required','requestId':rid},401)
        try:response=await call_next(request)
        except Exception:
            log.error('Request failed id=%s method=%s path=%s',rid,request.method,request.url.path)
            return JSONResponse({'detail':'Request failed. Refresh and retry.','requestId':rid},500)
        response.headers['X-Request-ID']=rid
        response.headers['X-Content-Type-Options']='nosniff'
        response.headers['Referrer-Policy']='no-referrer'
        if request.url.path.startswith('/api/'):response.headers['Cache-Control']='no-store'
        return response
