"""flaskr 接口自动化测试：真实 HTTP + SQL 落库校验。

前置：服务已启动
    flask --app flaskr run --port 5000
运行：
    python -m pytest tests/test_api_flaskr.py -v
"""
import os
import sqlite3
import uuid

import pytest
import requests

BASE_URL = os.environ.get("FLASKR_BASE_URL", "http://127.0.0.1:5000")
DB_PATH = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "instance", "flaskr.sqlite")
)
PASSWORD = "test1234"
TITLE_PREFIX = "autotest-"


# ---------- SQL 校验工具 ----------
def query(sql, params=()):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        return conn.execute(sql, params).fetchall()
    finally:
        conn.close()


def new_name():
    return f"tester_{uuid.uuid4().hex[:8]}"


def new_title():
    return TITLE_PREFIX + uuid.uuid4().hex[:8]


# ---------- 前置与清理 ----------
@pytest.fixture(scope="session", autouse=True)
def require_server():
    """本地没起服务就跳过；CI 上必须可用，否则判失败——防止"跳过"变成假绿。"""
    try:
        requests.get(BASE_URL + "/", timeout=3)
    except requests.RequestException as exc:
        msg = f"flaskr 未启动（{BASE_URL}）：{exc}"
        if os.environ.get("CI"):
            pytest.fail(msg)
        pytest.skip(msg)


@pytest.fixture(scope="session")
def cleanup():
    """登记本次跑出来的账号，全部结束后统一删掉（先子表后父表）。"""
    names = []
    yield names
    conn = sqlite3.connect(DB_PATH)
    try:
        for name in names:
            conn.execute(
                "DELETE FROM post WHERE author_id IN"
                " (SELECT id FROM user WHERE username = ?)",
                (name,),
            )
        for name in names:
            conn.execute("DELETE FROM user WHERE username = ?", (name,))
        conn.commit()
    finally:
        conn.close()


@pytest.fixture
def session():
    """独立会话 = 独立 Cookie 罐。"""
    with requests.Session() as s:
        yield s


@pytest.fixture
def user_name(cleanup):
    name = new_name()
    cleanup.append(name)
    return name


@pytest.fixture
def registered(session, user_name):
    r = session.post(
        f"{BASE_URL}/auth/register",
        data={"username": user_name, "password": PASSWORD},
        allow_redirects=False,
    )
    assert r.status_code == 302, f"注册应 302，实际 {r.status_code}"
    assert r.headers["Location"].endswith("/auth/login")
    return user_name


@pytest.fixture
def auth(session, registered):
    r = session.post(
        f"{BASE_URL}/auth/login",
        data={"username": registered, "password": PASSWORD},
        allow_redirects=False,
    )
    assert r.status_code == 302
    assert r.headers["Location"] == "/"
    return session


def login_as(session, username):
    session.post(
        f"{BASE_URL}/auth/register",
        data={"username": username, "password": PASSWORD},
        allow_redirects=False,
    )
    session.post(
        f"{BASE_URL}/auth/login",
        data={"username": username, "password": PASSWORD},
        allow_redirects=False,
    )
    return session


# ---------- 注册 ----------
def test_register_creates_user_in_db(registered):
    rows = query("SELECT id, username FROM user WHERE username = ?", (registered,))
    assert len(rows) == 1


def test_register_password_is_hashed(registered):
    row = query("SELECT password FROM user WHERE username = ?", (registered,))[0]
    assert row["password"] != PASSWORD          # 库里不能是明文
    assert row["password"].startswith(("pbkdf2:", "scrypt:"))


def test_register_duplicate_returns_200_with_error(session, registered):
    r = session.post(
        f"{BASE_URL}/auth/register",
        data={"username": registered, "password": PASSWORD},
        allow_redirects=False,
    )
    assert r.status_code == 200
    assert "already registered" in r.text


def test_register_missing_password(session):
    r = session.post(
        f"{BASE_URL}/auth/register",
        data={"username": new_name(), "password": ""},
        allow_redirects=False,
    )
    assert r.status_code == 200
    assert "Password is required." in r.text


# ---------- 登录与会话 ----------
def test_login_success_redirects_to_index(registered, session):
    r = session.post(
        f"{BASE_URL}/auth/login",
        data={"username": registered, "password": PASSWORD},
        allow_redirects=False,
    )
    assert r.status_code == 302
    assert r.headers["Location"] == "/"
    assert "session" in session.cookies


def test_login_wrong_password(session, registered):
    r = session.post(
        f"{BASE_URL}/auth/login",
        data={"username": registered, "password": "wrong-pwd"},
        allow_redirects=False,
    )
    assert r.status_code == 200
    assert "Incorrect password" in r.text
    assert "session" not in session.cookies


def test_index_is_public_for_guest(session):
    """首页对游客公开：不登录也能看帖子列表（flaskr 的设计意图）。"""
    r = session.get(f"{BASE_URL}/", allow_redirects=False)
    assert r.status_code == 200
    assert "Register" in r.text        # 游客看到注册入口
    assert "Log In" in r.text          # 以及登录入口
    assert "Log Out" not in r.text     # 不该出现登出


def test_create_requires_login(session):
    """真正的访问控制：未登录访问发帖页 → 302 到登录页。"""
    r = session.get(f"{BASE_URL}/create", allow_redirects=False)
    assert r.status_code == 302
    assert r.headers["Location"] == "/auth/login"



# ---------- 发帖 ----------
def test_create_post_redirects_and_shows_on_index(auth):
    title = new_title()
    r = auth.post(
        f"{BASE_URL}/create",
        data={"title": title, "body": "接口自动化正文"},
        allow_redirects=False,
    )
    assert r.status_code == 302
    assert r.headers["Location"] == "/"

    page = auth.get(f"{BASE_URL}/")
    assert page.status_code == 200
    assert title in page.text
    assert "Log Out" in page.text


def test_create_post_persisted_with_right_author(auth, registered):
    title = new_title()
    auth.post(
        f"{BASE_URL}/create",
        data={"title": title, "body": "落库校验"},
        allow_redirects=False,
    )

    user_id = query("SELECT id FROM user WHERE username = ?", (registered,))[0]["id"]
    posts = query("SELECT id, title, author_id FROM post WHERE title = ?", (title,))
    assert len(posts) == 1
    assert posts[0]["author_id"] == user_id


def test_create_without_title_keeps_form(auth):
    r = auth.post(
        f"{BASE_URL}/create", data={"title": "", "body": "x"}, allow_redirects=False
    )
    assert r.status_code == 200
    assert "Title is required." in r.text


# ---------- 越权与不存在 ----------
def test_update_others_post_forbidden(cleanup):
    alice, bob = new_name(), new_name()
    cleanup.extend([alice, bob])

    with requests.Session() as a, requests.Session() as b:
        login_as(a, alice)
        login_as(b, bob)

        a.post(
            f"{BASE_URL}/create",
            data={"title": new_title(), "body": "alice 的帖子"},
            allow_redirects=False,
        )
        post_id = query(
            "SELECT p.id FROM post p JOIN user u ON p.author_id = u.id"
            " WHERE u.username = ? ORDER BY p.id DESC LIMIT 1",
            (alice,),
        )[0]["id"]

        r = b.get(f"{BASE_URL}/{post_id}/update", allow_redirects=False)
        assert r.status_code == 403


def test_update_missing_post_returns_404(auth):
    r = auth.get(f"{BASE_URL}/999999/update", allow_redirects=False)
    assert r.status_code == 404
