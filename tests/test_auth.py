"""Single sign-on: access control and linking sign-in accounts to team members."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import auth
from app import app
from models import TeamMember, db

ISSUER = 'https://idp.example.test/realms/test'


class TestAuth(unittest.TestCase):
    def setUp(self):
        patcher = mock.patch.dict(app.config, {
            'TESTING': True, 'OIDC_ISSUER': ISSUER, 'OIDC_REQUIRE_VERIFIED_EMAIL': True, 'PUBLIC_URL': '',
        })
        patcher.start()
        self.addCleanup(patcher.stop)
        self.client = app.test_client()
        with app.app_context():
            member = TeamMember(name_en='auth_test', name_he='בדיקת התחברות', email='auth@example.test')
            db.session.add(member)
            db.session.commit()
            self.member_id = member.id
        self.addCleanup(self._delete_member)

    def _delete_member(self):
        with app.app_context():
            TeamMember.query.filter(TeamMember.name_en.like('auth_test%')).delete()
            db.session.commit()

    def _sign_in(self, sub='account-1', email='auth@example.test', verified=True):
        client = app.test_client()
        claims = {'sub': sub, 'email': email, 'email_verified': verified, 'name': 'Auth Test'}
        with mock.patch.object(auth, '_client') as idp:
            idp.return_value.authorize_access_token.return_value = {'userinfo': claims}
            self.assertEqual(client.get('/auth/callback').status_code, 302)
        return client

    def _account(self):
        with app.app_context():
            return db.session.get(TeamMember, self.member_id).oidc_account

    def test_requires_sign_in(self):
        page = self.client.get('/?view=gantt')
        self.assertEqual(page.status_code, 302)
        self.assertIn('/login?next=', page.headers['Location'])
        for path in ('/api/tasks', '/api/backup/all', '/api/system/settings'):
            self.assertEqual(self.client.get(path).status_code, 401, path)
        self.assertEqual(self.client.post('/api/tasks', json={}).status_code, 401)
        self.assertEqual(self.client.get('/api/version').status_code, 200)

    def test_open_when_not_configured(self):
        with mock.patch.dict(app.config, {'OIDC_ISSUER': ''}):
            self.assertEqual(self.client.get('/').status_code, 200)
            self.assertEqual(self.client.get('/api/tasks').status_code, 200)

    def test_links_by_email_and_stays_linked(self):
        client = self._sign_in(email='Auth@Example.test')
        self.assertIn('בדיקת התחברות', client.get('/').get_data(as_text=True))
        self.assertEqual(self._account(), f'{ISSUER}#account-1')
        # The directory email changed: same account, same member
        page = self._sign_in(email='renamed@example.test').get('/').get_data(as_text=True)
        self.assertNotIn('עוד לא מקושר', page)

    def test_other_account_cannot_take_over(self):
        self._sign_in().get('/')
        page = self._sign_in(sub='account-2').get('/').get_data(as_text=True)
        self.assertIn('עוד לא מקושר', page)
        self.assertEqual(self._account(), f'{ISSUER}#account-1')

    def test_unverified_email_is_not_linked(self):
        self.assertIn('עוד לא מקושר', self._sign_in(verified=False).get('/').get_data(as_text=True))
        self.assertIsNone(self._account())

    def test_member_email_rules(self):
        client = self._sign_in()
        client.get('/')
        url = f'/api/members/{self.member_id}'
        self.assertEqual(client.put(url, json={'email': 'not-an-email'}).status_code, 400)
        duplicate = client.post('/api/members', json={
            'name_en': 'auth_test2', 'name_he': 'כפול', 'email': 'AUTH@example.test'
        })
        self.assertEqual(duplicate.status_code, 400)
        client.put(url, json={'name_he': 'שם חדש', 'email': 'auth@example.test'})
        self.assertIsNotNone(self._account())
        client.put(url, json={'email': 'new@example.test'})
        self.assertIsNone(self._account())

    def test_next_stays_on_site(self):
        for target in ('https://evil.test', '//evil.test', '/\\evil.test', None):
            self.assertEqual(auth._safe_next(target), '/')
        self.assertEqual(auth._safe_next('/?view=gantt'), '/?view=gantt')


if __name__ == '__main__':
    unittest.main()
