from app.mcp_security import valid_redirect, verify_pkce


def test_pkce_rfc7636_s256_vector_and_rejections():
    verifier = 'dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk'
    challenge = 'E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM'
    assert verify_pkce(verifier, challenge)
    assert not verify_pkce(verifier + 'x', challenge)
    assert not verify_pkce('short', challenge)
    assert not verify_pkce(verifier, verifier)
    assert not verify_pkce(verifier, challenge + '=')


def test_redirects_are_exact_and_do_not_accept_lookalike_hosts():
    assert valid_redirect('https://chatgpt.com/connector_platform_oauth_redirect')
    assert valid_redirect('https://chatgpt.com/connector/oauth/callback_123')
    assert valid_redirect('https://claude.ai/api/mcp/auth_callback')
    for url in (
        'https://chatgpt.com.evil.test/connector_platform_oauth_redirect',
        'https://chatgpt.com@evil.test/connector_platform_oauth_redirect',
        'https://chatgpt.com:443/connector_platform_oauth_redirect',
        'http://chatgpt.com/connector_platform_oauth_redirect',
        'https://claude.ai/api/mcp/auth_callback?next=https://evil.test',
        'https://chatgpt.com/connector/oauth/../other',
        'https://chatgpt.com/connector/oauth/',
    ):
        assert not valid_redirect(url)
