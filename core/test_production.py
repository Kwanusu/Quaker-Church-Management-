import unittest

from quaker_church_mangement_system.production import configuration_errors


class ProductionTests(unittest.TestCase):
    env = dict(
        DJANGO_SECRET_KEY='s' * 50, FIELD_ENCRYPTION_KEY='k' * 50,
        RENDER_EXTERNAL_HOSTNAME='api.example.org', DATABASE_URL='postgresql://db/app',
        REDIS_URL='redis://redis:6379', SUPABASE_PROJECT_REF='project', SUPABASE_BUCKET='media',
        SUPABASE_S3_KEY_ID='id', SUPABASE_S3_SECRET='secret', EMAIL_HOST='smtp.example.org',
        DEFAULT_FROM_EMAIL='mail@example.org', FRONTEND_URL='https://example.org',
        API_PUBLIC_URL='https://api.example.org', CORS_ALLOWED_ORIGINS='https://example.org',
    )

    def test_valid(self):
        self.assertEqual(configuration_errors(self.env, False), [])

    def test_required(self):
        for key in self.env:
            with self.subTest(key=key):
                env = self.env.copy()
                del env[key]
                self.assertTrue(configuration_errors(env, False))

    def test_invalid(self):
        self.assertTrue(configuration_errors(self.env, True))
        for key, value in dict(
            DATABASE_URL='sqlite:///local', REDIS_URL='redis://host:bad',
            DJANGO_ALLOWED_HOSTS='*', FIELD_ENCRYPTION_KEY=self.env['DJANGO_SECRET_KEY'],
            FRONTEND_URL='http://localhost', API_PUBLIC_URL='https://user:password@example.org',
            CORS_ALLOWED_ORIGINS='https://other.org', TENANT_URL_SCHEME='http',
        ).items():
            with self.subTest(key=key):
                errors = configuration_errors({**self.env, key: value}, False)
                self.assertTrue(errors)
                self.assertNotIn(value, str(errors))
