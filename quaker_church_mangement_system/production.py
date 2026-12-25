"""Offline checks for the production deployment. Never include values in errors."""
from urllib.parse import urlsplit


def valid_url(value, schemes, *, origin=False):
    try:
        url = urlsplit(value)
        if not url.hostname or url.scheme not in schemes or url.port == 0:
            return False
        if origin:
            return (value == f'https://{url.netloc}' and url.username is None
                    and url.hostname not in {'localhost', '127.0.0.1', '::1'}
                    and not any(c.isspace() for c in value))
        return True
    except ValueError:
        return False


def configuration_errors(env, debug):
    errors = []
    if debug:
        errors.append('DJANGO_DEBUG must be false')
    for key in ('DJANGO_SECRET_KEY', 'FIELD_ENCRYPTION_KEY'):
        if len(env.get(key, '').strip()) < 32 or env[key].startswith(('change-me', 'django-insecure')):
            errors.append(key)
    if env.get('DJANGO_SECRET_KEY') == env.get('FIELD_ENCRYPTION_KEY'):
        errors.append('keys must be distinct')
    hosts = [h.strip() for h in env.get('DJANGO_ALLOWED_HOSTS', '').split(',') if h.strip()]
    if '*' in hosts or not (hosts or env.get('RENDER_EXTERNAL_HOSTNAME')):
        errors.append('DJANGO_ALLOWED_HOSTS')
    if env.get('DATABASE_URL'):
        if not valid_url(env['DATABASE_URL'], {'postgres', 'postgresql'}):
            errors.append('DATABASE_URL')
    elif not env.get('POSTGRES_DB', '').strip():
        errors.append('DATABASE_URL or POSTGRES_DB')
    if not valid_url(env.get('REDIS_URL', ''), {'redis', 'rediss'}):
        errors.append('REDIS_URL')
    for key in ('SUPABASE_PROJECT_REF', 'SUPABASE_BUCKET', 'SUPABASE_S3_KEY_ID',
                'SUPABASE_S3_SECRET', 'EMAIL_HOST', 'DEFAULT_FROM_EMAIL'):
        if not env.get(key, '').strip():
            errors.append(key)
    for key in ('FRONTEND_URL', 'API_PUBLIC_URL'):
        if not valid_url(env.get(key, ''), {'https'}, origin=True):
            errors.append(key)
    origins = [v.strip() for v in env.get('CORS_ALLOWED_ORIGINS', '').split(',')]
    if env.get('FRONTEND_URL') not in origins or not all(
            valid_url(v, {'https'}, origin=True) for v in origins):
        errors.append('CORS_ALLOWED_ORIGINS')
    if env.get('TENANT_URL_SCHEME', 'https') != 'https':
        errors.append('TENANT_URL_SCHEME')
    return errors
