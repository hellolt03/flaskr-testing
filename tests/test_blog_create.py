"""模块 4：发帖 /create

对应用例表 CRT-01 ~ CRT-07。
/create 加了 @login_required，未登录一律 302，所以凡是要发帖成功的用例都先登录。
"""

import pytest

from flaskr.db import get_db


def _page(response):
    return response.get_data(as_text=True)


def _post_count(app):
    with app.app_context():
        return get_db().execute("SELECT COUNT(*) AS n FROM post").fetchone()["n"]


def _login_test(client):
    """用例表里那句「① POST /auth/login（test/test）」的封装。"""
    client.post("/auth/login", data={"username": "test", "password": "test"})


def test_crt01_create_success(client, app):
    """CRT-01 发帖成功：302 跳转 /，post 表新增 1 行，author_id 是 test，且排在最前。"""
    _login_test(client)
    before = _post_count(app)

    response = client.post(
        "/create", data={"title": "t_new", "body": "b_new"}
    )

    assert response.status_code == 302
    assert response.headers["Location"] == "/"
    assert _post_count(app) == before + 1

    with app.app_context():
        row = get_db().execute(
            "SELECT author_id FROM post WHERE title = 't_new'"
        ).fetchone()
    assert row is not None
    assert row["author_id"] == 1, "author_id 存的是整数 id，不是用户名"

    body = _page(client.get("/"))
    assert body.index("t_new") < body.index("test title")


def test_crt02_create_without_login(client, app):
    """CRT-02 未登录发帖：302 跳转登录页，表行数不变。"""
    before = _post_count(app)

    response = client.post(
        "/create", data={"title": "t1", "body": "b1"}
    )

    assert response.status_code == 302
    assert response.headers["Location"] == "/auth/login"
    assert _post_count(app) == before, "被拦截的请求不能落库"


def test_crt03_title_empty(client, app):
    """CRT-03 标题为空：200 留在页面 + Title is required.，表行数不变。"""
    _login_test(client)
    before = _post_count(app)

    response = client.post(
        "/create", data={"title": "", "body": "b1"}
    )

    assert response.status_code == 200
    assert "Title is required." in _page(response)
    assert _post_count(app) == before


@pytest.mark.xfail(
    reason="需求空白 U-05：标题无长度上限，500 字符会被直接接受，待产品确认",
    strict=False,
)
def test_crt04_title_500_chars(client, app):
    """CRT-04 标题 500 字符（超长探测）：期望被拒绝并给出提示。

    需求规格说明书 U-05 明确写了「标题长度未规定」，
    所以这里断言的是合理预期，不是当前行为。用 xfail 记录缺口。
    """
    _login_test(client)
    before = _post_count(app)

    response = client.post(
        "/create", data={"title": "a" * 500, "body": "b1"}
    )

    assert response.status_code == 200, "期望超长标题被退回发帖页"
    assert "too long" in _page(response).lower(), "期望给出长度超限的提示"
    assert _post_count(app) == before


def test_crt05_xss_escaped(client, app):
    """CRT-05 正文含 HTML 标签：发帖成功，但页面上必须是转义后的文本。

    两个断言必须成对写：
      - 转义后的 &lt;script&gt; 必须出现（证明转义生效）
      - 原始串 <script>alert(1)</script> 必须不出现（证明没被当 HTML 塞进去）
    只写第一条不够——万一页面别处恰好有这段字面量，就会误判通过。
    """
    _login_test(client)

    response = client.post(
        "/create",
        data={"title": "t_xss", "body": "<script>alert(1)</script>"},
    )
    assert response.status_code == 302

    body = _page(client.get("/"))

    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in body, "应转义显示"
    assert "<script>alert(1)</script>" not in body, "不能原样输出可执行脚本"


@pytest.mark.xfail(
    reason="需求空白 U-04：create 只校验 title，正文为空也能发帖成功，待产品确认",
    strict=False,
)
def test_crt06_body_empty(client, app):
    """CRT-06 正文为空（需求空白 U-04）：期望被拒绝。

    schema.sql 里 body 是 NOT NULL，但空字符串 '' 满足 NOT NULL，
    而 blog.create 只判断了 title，所以实际会成功。用 xfail 记录缺口。
    """
    _login_test(client)
    before = _post_count(app)

    response = client.post(
        "/create", data={"title": "t_emptybody", "body": ""}
    )

    assert response.status_code == 200, "期望空正文被退回发帖页"
    assert _post_count(app) == before


def test_crt07_create_page_without_login(client):
    """CRT-07 未登录访问发帖页：302 跳转登录页。"""
    response = client.get("/create")

    assert response.status_code == 302
    assert response.headers["Location"] == "/auth/login"
