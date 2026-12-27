"""模块 5：编辑与删除 /<id>/update、/<id>/delete

对应用例表 EDT-01 ~ EDT-05、DEL-01 ~ DEL-05。
data.sql 预置帖子 id=1，作者 test（id=1）；另一个用户 other（id=2）。

这三层判断的顺序决定了状态码，务必记牢：
    @login_required        → 未登录：302 到登录页（装饰器在视图外层，最先执行）
    get_post() 里 abort(404) → 已登录但帖子不存在：404
    get_post() 里 abort(403) → 已登录、帖子存在、但不是作者：403
"""

from flaskr.db import get_db


def _page(response):
    return response.get_data(as_text=True)


def _login(client, username):
    client.post("/auth/login", data={"username": username, "password": "test"})


def _find_post(app, post_id=1):
    """按 id 查一条帖子，查不到返回 None。"""
    with app.app_context():
        return get_db().execute(
            "SELECT id, title, body FROM post WHERE id = ?", (post_id,)
        ).fetchone()


# ---------- EDT-01 ~ EDT-05 ----------

def test_edt01_author_updates_own_post(client, app):
    """EDT-01 作者编辑自己的帖子：302 跳转 /，库里的值确实变了。"""
    _login(client, "test")

    response = client.post(
        "/1/update", data={"title": "t_edited", "body": "b_edited"}
    )

    assert response.status_code == 302
    assert response.headers["Location"] == "/"

    row = _find_post(app, 1)
    assert row["title"] == "t_edited"
    assert row["body"] == "b_edited"


def test_edt02_non_author_cannot_update(client, app):
    """EDT-02 非作者编辑他人帖子：403，且数据一个字都不能变。

    「拒绝」和「数据未变」是两个独立的断言：
    403 只证明请求被挡住，查库才证明数据真没被动过。
    """
    _login(client, "other")

    response = client.post(
        "/1/update", data={"title": "hacked", "body": "x"}
    )

    assert response.status_code == 403

    row = _find_post(app, 1)
    assert row["title"] == "test title", "越权请求不能修改数据"


def test_edt03_update_nonexistent_post(client):
    """EDT-03 编辑不存在的帖子：404。

    已登录才能走到 get_post()，否则会先被 login_required 拦成 302。
    """
    _login(client, "test")

    response = client.get("/999/update")

    assert response.status_code == 404


def test_edt04_update_page_without_login(client):
    """EDT-04 未登录访问编辑页：302 跳转登录页（单步用例，不编号）。"""
    response = client.get("/1/update")

    assert response.status_code == 302
    assert response.headers["Location"] == "/auth/login"


def test_edt05_update_title_empty(client, app):
    """EDT-05 编辑时标题置空：200 留在页面 + Title is required.，原值保持不变。"""
    _login(client, "test")

    response = client.post(
        "/1/update", data={"title": "", "body": "x"}
    )

    assert response.status_code == 200
    assert "Title is required." in _page(response)

    row = _find_post(app, 1)
    assert row["title"] == "test title", "校验失败时不能写库"


# ---------- DEL-01 ~ DEL-05 ----------

def test_del01_author_deletes_own_post(client, app):
    """DEL-01 作者删除自己的帖子：302 跳转 /，库里没了，列表也不显示。"""
    _login(client, "test")

    response = client.post("/1/delete")

    assert response.status_code == 302
    assert response.headers["Location"] == "/"

    assert _find_post(app, 1) is None, "删除后库里不应还有 id=1"

    assert "test title" not in _page(client.get("/"))


def test_del02_non_author_cannot_delete(client, app):
    """DEL-02 非作者删除他人帖子：403，记录仍然存在。"""
    _login(client, "other")

    response = client.post("/1/delete")

    assert response.status_code == 403
    assert _find_post(app, 1) is not None, "越权删除不能生效"


def test_del03_delete_nonexistent_post(client):
    """DEL-03 删除不存在的帖子：404。"""
    _login(client, "test")

    response = client.post("/999/delete")

    assert response.status_code == 404


def test_del04_get_method_not_allowed(client):
    """DEL-04 用 GET 请求删除接口：405。

    这条很有意思：405 是路由匹配阶段产生的，早于 login_required，
    所以其实登不登录都是 405。前置条件里的登录对它没有影响，
    保留它只是为了让用例看起来和其他几条一致。
    换个说法：这条测的是「路由只注册了 POST」这件事，和权限无关。
    """
    _login(client, "test")

    response = client.get("/1/delete")

    assert response.status_code == 405


def test_del05_delete_without_login(client, app):
    """DEL-05 未登录删除帖子：302 跳转登录页，记录还在（单步用例，不编号）。"""
    response = client.post("/1/delete")

    assert response.status_code == 302
    assert response.headers["Location"] == "/auth/login"

    assert _find_post(app, 1) is not None, "未登录的删除请求不能生效"
