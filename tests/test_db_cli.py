"""补充用例：命令行 init-db

不对应用例表，属于基础设施自检。
补它的原因很实际：不写这条，flaskr/db.py 的 init_db_command 两行永远是红的，
覆盖率停在 99%。既然只差一步，就补上。
"""


def test_cli_init_db(runner):
    """runner.invoke 模拟在终端敲 flask init-db，检查它能建表并打印提示。"""
    result = runner.invoke(args=["init-db"])

    assert "Initialized the database." in result.output
