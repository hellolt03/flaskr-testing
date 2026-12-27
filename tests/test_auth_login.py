"""模块 2：登录与登出 /auth/login、/auth/logout

对应用例表 LOG-01 ~ LOG-07。
data.sql 预置两个用户 test / other，密码都是 test。
"""


def _page(response):
    return response.get_data(as_text=True)


def test_log01_login_success(client):
    """LOG-01 登录成功：302 跳转 /，session["user_id"] 等于该用户 id。"""
    response = client.post(
        "/auth/login", data={"username": "test", "password": "test"}
    )

    assert response.status_code == 302
    assert response.headers["Location"] == "/"

    with client.session_transaction() as session:
        assert session["user_id"] == 1, "test 在 data.sql 里是第 1 个插入的用户"


def test_log02_username_not_exist(client):
    """LOG-02 用户名不存在：200 + Incorrect username.，且没有建立登录态。"""
    response = client.post(
        "/auth/login", data={"username": "nobody", "password": "test"}
    )

    assert response.status_code == 200
    assert "Incorrect username." in _page(response)

    with client.session_transaction() as session:
        assert "user_id" not in session


def test_log03_wrong_password(client):
    """LOG-03 密码错误：200 + Incorrect password.，且没有建立登录态。"""
    response = client.post(
        "/auth/login", data={"username": "test", "password": "wrong"}
    )

    assert response.status_code == 200
    assert "Incorrect password." in _page(response)

    with client.session_transaction() as session:
        assert "user_id" not in session


def test_log04_sql_injection(client):
    """LOG-04 SQL 注入尝试：登录必须失败，证明用了参数化查询。

    载荷 ' OR '1'='1 的思路是把查询条件撑成恒真：
        SELECT * FROM user WHERE username = '' OR '1'='1'
    如果代码是字符串拼接，这条会查出表里所有用户，登录就被绕过。
    应用用的是 "WHERE username = ?" 占位符，载荷会被当成普通字符串，
    查不到任何用户，于是走到 Incorrect username.。
    """
    response = client.post(
        "/auth/login", data={"username": "' OR '1'='1", "password": "x"}
    )

    assert response.status_code == 200
    assert "Incorrect username." in _page(response)

    with client.session_transaction() as session:
        assert "user_id" not in session, "注入载荷不能建立登录态"


def test_log05_login_page_ok(client):
    """LOG-05 登录页可访问：200 + 页面含 Log In。"""
    response = client.get("/auth/login")

    assert response.status_code == 200
    assert "Log In" in _page(response)


def test_log06_logout_success(client):
    """LOG-06 登出成功：302 跳转 /，session 中的 user_id 被清掉。"""
    client.post("/auth/login", data={"username": "test", "password": "test"})

    response = client.get("/auth/logout")

    assert response.status_code == 302
    assert response.headers["Location"] == "/"

    with client.session_transaction() as session:
        assert "user_id" not in session


def test_log07_protected_page_after_logout(client):
    """LOG-07 登出后访问受保护页面：应被重定向到登录页（验证登录态真的失效）。"""
    client.post("/auth/login", data={"username": "test", "password": "test"})
    client.get("/auth/logout")

    response = client.get("/create")

    assert response.status_code == 302
    assert response.headers["Location"] == "/auth/login"
