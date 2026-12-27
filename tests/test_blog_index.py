"""模块 3：帖子列表 /

对应用例表 LST-01 ~ LST-06。
data.sql 预置 1 条帖子：id=1，标题 "test title"，正文 "testbody"，作者 test，创建于 2018-01-01。
"""

from flaskr.db import get_db


def _page(response):
    return response.get_data(as_text=True)


def test_lst01_anonymous_browse(client):
    """LST-01 未登录可浏览：200 + 含 Posts，但不显示 New 入口。

    这里断言的是 href="/create" 这个链接，不是 "New" 三个字母。
    因为 "New" 可能出现在别处，而 href 才是「入口是否存在」的唯一证据。
    """
    response = client.get("/")

    assert response.status_code == 200
    body = _page(response)
    assert "Posts" in body
    assert 'href="/create"' not in body, "未登录不应看到发帖入口"


def test_lst02_post_fields_rendered(client):
    """LST-02 帖子字段展示正确：标题、作者、日期、正文都要出现。"""
    body = _page(client.get("/"))

    assert "test title" in body, "标题缺失"
    assert "by test on 2018-01-01" in body, "作者与日期渲染格式不对"
    assert "testbody" in body, "正文缺失（data.sql 里是 'test' || 'body' 拼出来的）"


def test_lst03_order_by_created_desc(client):
    """LST-03 列表按创建时间倒序：新发的帖排在旧帖前面。

    做法是比较两次出现的位置。字符串 index 越小越靠前，
    所以「newer 的位置 < test title 的位置」等价于「newer 排在前面」。
    这比断言「页面看起来对不对」精确得多，也不依赖具体 HTML 结构。
    """
    client.post("/auth/login", data={"username": "test", "password": "test"})
    client.post("/create", data={"title": "newer", "body": "x"})

    body = _page(client.get("/"))

    assert "newer" in body
    assert "test title" in body
    assert body.index("newer") < body.index("test title"), "新帖应排在 2018 年那条前面"


def test_lst04_author_sees_edit_link(client):
    """LST-04 作者本人可见 Edit 链接：同时能看到 New 入口。"""
    client.post("/auth/login", data={"username": "test", "password": "test"})

    body = _page(client.get("/"))

    assert 'href="/1/update"' in body, "作者应看到自己帖子的编辑链接"
    assert 'href="/create"' in body, "已登录应看到发帖入口"


def test_lst05_non_author_cannot_see_edit_link(client):
    """LST-05 非作者不可见 Edit 链接：但 New 入口仍然要给。

    两个断言一正一反，缺一个就不能说明问题：
    只断言「看不到」可能是页面整个没渲染；配上「能看到 New」才证明
    页面正常，只是按权限过滤了 Edit。
    """
    client.post("/auth/login", data={"username": "other", "password": "test"})

    body = _page(client.get("/"))

    assert 'href="/1/update"' not in body, "非作者不应看到别人的编辑链接"
    assert 'href="/create"' in body, "已登录仍应看到发帖入口"


def test_lst06_empty_list(client, app):
    """LST-06 无帖子时页面正常：200 + 含 Posts + 不含任何帖子内容。

    前置条件「无帖子」需要自己在用例里造出来：
    app 这个 fixture 每次都会灌 data.sql，所以先清空 post 表。
    """
    with app.app_context():
        db = get_db()
        db.execute("DELETE FROM post")
        db.commit()

    response = client.get("/")

    assert response.status_code == 200
    body = _page(response)
    assert "Posts" in body, "空列表也应有标题"
    assert "test title" not in body, "清空后不应还残留帖子"
