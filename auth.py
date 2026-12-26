"""
Optional single sign-on through an OpenID Connect provider (Keycloak, which can federate Active Directory).

Sign-in is off until OIDC_ISSUER is set. When it is on, every page and API call needs a session,
and the signed-in account is linked to an existing team member by email. Tasks are never touched:
they keep pointing at the member, and the link only says which account that member signs in with.
"""
import logging
import os
import secrets
from datetime import timedelta
from urllib.parse import urlencode

from authlib.integrations.flask_client import OAuth
from flask import Blueprint, current_app, g, jsonify, redirect, render_template, request, session, url_for

from models import TeamMember, db
from settings_store import load_settings

logger = logging.getLogger(__name__)
bp = Blueprint('auth', __name__)

# /api/version serves the container health check. The MCP endpoints have their own key (MCP_API_KEY).
PUBLIC_ENDPOINTS = {
    'static', 'auth.login', 'auth.callback', 'auth.logout',
    'api_version', 'mcp_http_endpoint', 'mcp_sse_endpoint', 'mcp_sse_messages',
}


def _env_flag(name, default):
    return os.environ.get(name, default).strip().lower() in ('1', 'true', 'yes')


def _load_secret_key(instance_path):
    """Session signing key: SECRET_KEY, or one generated once and shared by all workers."""
    if os.environ.get('SECRET_KEY'):
        return os.environ['SECRET_KEY']
    path = os.path.join(instance_path, 'secret_key')
    os.makedirs(instance_path, exist_ok=True)
    if not os.path.exists(path):
        # Written aside and hard-linked into place, so another worker never reads a partial key
        tmp_path = f'{path}.{os.getpid()}.tmp'
        fd = os.open(tmp_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, 'w', encoding='ascii') as f:
            f.write(secrets.token_hex(32))
        try:
            os.link(tmp_path, path)
            os.remove(tmp_path)
        except FileExistsError:
            os.remove(tmp_path)
        except OSError:
            # The volume does not support hard links
            os.replace(tmp_path, path)
    with open(path, encoding='ascii') as f:
        return f.read().strip()


def init_app(app):
    load_settings()
    app.config.update(
        SECRET_KEY=_load_secret_key(app.instance_path),
        SESSION_COOKIE_NAME='teamtasks_session',
        SESSION_COOKIE_SAMESITE='Lax',
        SESSION_COOKIE_SECURE=_env_flag('SESSION_COOKIE_SECURE', '0'),
        PERMANENT_SESSION_LIFETIME=timedelta(hours=12),
        OIDC_ISSUER=os.environ.get('OIDC_ISSUER', '').strip().rstrip('/'),
        OIDC_CLIENT_ID=os.environ.get('OIDC_CLIENT_ID', 'teamtasks').strip(),
        OIDC_CLIENT_SECRET=os.environ.get('OIDC_CLIENT_SECRET', '').strip(),
        OIDC_REQUIRE_VERIFIED_EMAIL=_env_flag('OIDC_REQUIRE_VERIFIED_EMAIL', '1'),
        # Public address of the site. Needed behind a proxy that terminates TLS.
        PUBLIC_URL=os.environ.get('PUBLIC_URL', '').strip().rstrip('/'),
    )
    app.register_blueprint(bp)
    app.before_request(_require_login)
    app.context_processor(lambda: {'auth_user': session.get('user') if is_enabled() else None,
                                   'auth_member': current_member()})


def is_enabled():
    return bool(current_app.config.get('OIDC_ISSUER'))


def _client():
    oauth = current_app.extensions.get('teamtasks_oauth')
    if oauth is None:
        cfg = current_app.config
        oauth = OAuth(current_app)
        oauth.register(
            'oidc',
            client_id=cfg['OIDC_CLIENT_ID'],
            client_secret=cfg['OIDC_CLIENT_SECRET'] or None,
            server_metadata_url=f"{cfg['OIDC_ISSUER']}/.well-known/openid-configuration",
            client_kwargs={'scope': 'openid email profile', 'code_challenge_method': 'S256', 'timeout': 10},
        )
        current_app.extensions['teamtasks_oauth'] = oauth
    return oauth.oidc


def _public_url(endpoint):
    base = current_app.config['PUBLIC_URL']
    return base + url_for(endpoint) if base else url_for(endpoint, _external=True)


def _safe_next(target):
    """Only paths on this site, so the login link cannot be used to redirect elsewhere."""
    if target and target.startswith('/') and not target.startswith('//') and '\\' not in target \
            and target.isprintable():
        return target
    return '/'


def _require_login():
    if not is_enabled() or request.endpoint in PUBLIC_ENDPOINTS:
        return None
    if session.get('user'):
        if not request.path.startswith('/api/'):
            current_member()  # Link by email before the page loads its data
        return None
    if request.path.startswith('/api/') or request.method != 'GET':
        return jsonify({'success': False, 'error': 'יש להתחבר מחדש', 'login_required': True}), 401
    return redirect(url_for('auth.login', next=request.full_path.rstrip('?')))


def _error_page(message, status):
    return render_template('auth_error.html', message=message), status


@bp.route('/login')
def login():
    if not is_enabled():
        return redirect('/')
    session['next'] = _safe_next(request.args.get('next'))
    try:
        return _client().authorize_redirect(_public_url('auth.callback'))
    except Exception:
        logger.exception('Could not reach the sign-in server')
        return _error_page('שרת ההתחברות לא זמין כרגע. נסו שוב בעוד רגע.', 503)


@bp.route('/auth/callback')
def callback():
    if not is_enabled():
        return redirect('/')
    try:
        claims = _client().authorize_access_token()['userinfo']
    except Exception:
        logger.exception('Sign-in failed')
        return _error_page('ההתחברות לא הושלמה. נסו להתחבר שוב.', 400)

    target = _safe_next(session.get('next'))
    session.clear()
    session.permanent = True
    session['user'] = {
        'sub': claims['sub'],
        'email': (claims.get('email') or '').strip().lower(),
        'email_verified': claims.get('email_verified') is True,
        'name': claims.get('name') or claims.get('preferred_username') or claims.get('email') or '',
    }
    return redirect(target)


@bp.route('/logout')
def logout():
    session.clear()
    if not is_enabled():
        return redirect('/')
    try:
        end_session = _client().load_server_metadata().get('end_session_endpoint')
    except Exception:
        logger.exception('Could not reach the sign-in server for logout')
        end_session = None
    if not end_session:
        return _error_page('התנתקת מהאתר.', 200)
    return redirect(end_session + '?' + urlencode({
        'client_id': current_app.config['OIDC_CLIENT_ID'],
        'post_logout_redirect_uri': _public_url('index'),
    }))


def current_member():
    """The team member linked to the signed-in account, or None."""
    if not is_enabled() or not session.get('user'):
        return None
    if 'auth_member' not in g:
        g.auth_member = _find_or_link_member(session['user'])
    return g.auth_member


def _find_or_link_member(user):
    """Find the member already linked to this account, or link the one with the same email.

    The provider's account id is stored on first sign-in, so later email changes in the directory
    do not break the link, and a different account cannot take over a linked member.
    """
    issuer_prefix = current_app.config['OIDC_ISSUER'] + '#'
    account = issuer_prefix + user['sub']
    member = TeamMember.query.filter_by(oidc_account=account).first()
    if member or not user['email']:
        return member
    if current_app.config['OIDC_REQUIRE_VERIFIED_EMAIL'] and not user['email_verified']:
        return None

    member = TeamMember.query.filter_by(email=user['email']).first()
    if member is None:
        return None
    if member.oidc_account and member.oidc_account.startswith(issuer_prefix):
        logger.warning('Member %s is already linked to a different sign-in account', member.id)
        return None
    member.oidc_account = account
    db.session.commit()
    return member
