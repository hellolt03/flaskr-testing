from flaskr import create_app


def test_config():
    """不传 test_config 时不是测试模式，传了才是。"""
    assert not create_app().testing
    assert create_app({"TESTING": True}).testing


def test_index_ok(client):
    """未登录时首页应正常返回，并渲染出 Posts 标题。"""
    response = client.get("/")
    assert response.status_code == 200
    assert "Posts" in response.get_data(as_text=True)
