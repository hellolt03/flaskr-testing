"""模块 1：注册 /auth/register

对应用例表 REG-01 ~ REG-07（docs/测试用例设计表.md）。
每条函数的 docstring 第一行写明用例编号，便于和表对照审查。
"""

import pytest

from flaskr.db import get_db


# ---------- 本文件用到的两个小工具 ----------

def _page(response):
    """把响应体按文本取出来，方便做 in 判断。"""
    return response.get_data(as_text=True)


def _user_count(app):
    """查 user 表当前行数。数据库操作必须先进应用上下文。"""
    with app.app_context():
        return get_db().execute("SELECT COUNT(*) AS n FROM user").fetchone()["n"]


# ---------- REG-01 ~ REG-07 ----------

def test_reg01_register_success(client, app):
    """REG-01 注册成功：302 跳转 /auth/login，user 表新增 1 行。"""
    before = _user_count(app)

    response = client.post(
        "/auth/register", data={"username": "a", "password": "a"}
    )

    assert response.status_code == 302
    assert response.headers["Location"] == "/auth/login"
    assert _user_count(app) == before + 1


def test_reg02_username_empty(client, app):
    """REG-02 用户名为空：200 留在页面 + Username is required.，表行数不变。"""
    before = _user_count(app)

    response = client.post(
        "/auth/register", data={"username": "", "password": "a"}
    )

    assert response.status_code == 200
    assert "Username is required." in _page(response)
    assert _user_count(app) == before


def test_reg03_password_empty(client, app):
    """REG-03 密码为空：200 + Password is required.，表行数不变。"""
    before = _user_count(app)

    response = client.post(
        "/auth/register", data={"username": "c", "password": ""}
    )

    assert response.status_code == 200
    assert "Password is required." in _page(response)
    assert _user_count(app) == before


def test_reg04_username_duplicated(client, app):
    """REG-04 用户名重复：200 + User test is already registered.，表行数不变。

    data.sql 已预置用户 test，所以这里直接拿占用中的用户名去注册。
    该断言依赖 SQLite 的 UNIQUE 约束抛 IntegrityError，应用捕获后转成提示文案。
    """
    before = _user_count(app)

    response = client.post(
        "/auth/register", data={"username": "test", "password": "a"}
    )

    assert response.status_code == 200
    assert "User test is already registered." in _page(response)
    assert _user_count(app) == before


def test_reg05_password_hashed(client, app):
    """REG-05 密码哈希存储：库里存的不是明文，且以 scrypt: 开头（NFR-01）。"""
    response = client.post(
        "/auth/register", data={"username": "b", "password": "b"}
    )
    assert response.status_code == 302

    with app.app_context():
        row = get_db().execute(
            "SELECT password FROM user WHERE username = 'b'"
        ).fetchone()

    assert row is not None, "注册成功后库里应当能查到 b"
    assert row["password"] != "b", "库里不能存明文密码"
    assert row["password"].startswith("scrypt:"), (
        f"werkzeug 3.x 默认算法应为 scrypt，实际是 {row['password'][:20]}..."
    )


def test_reg06_username_1_char(client, app):
    """REG-06 用户名下界 1 字符：可以注册成功（需求未规定最短长度）。"""
    response = client.post(
        "/auth/register", data={"username": "z", "password": "a"}
    )

    assert response.status_code == 302
    assert response.headers["Location"] == "/auth/login"


@pytest.mark.xfail(
    reason="需求空白 U-01：用户名无长度上限，200 字符会被直接接受，待产品确认",
    strict=False,
)
def test_reg07_username_200_chars(client, app):
    """REG-07 用户名 200 字符（超长探测）：期望被拒绝并给出提示。

    这是「需求空白探测」用例，不是普通用例。
    需求规格说明书 U-01 明确写了「用户名长度未规定」，所以这里断言的是
    「应该被拒绝」这个合理预期，而不是代码当前的实际行为。
    结果用 xfail 记录：失败说明需求缺口存在，xpass 说明后来补上了限制。
    """
    response = client.post(
        "/auth/register", data={"username": "a" * 200, "password": "a"}
    )

    assert response.status_code == 200, "期望超长用户名被退回注册页"
    assert "too long" in _page(response).lower(), "期望给出长度超限的提示"
