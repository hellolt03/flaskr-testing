# Flaskr 测试实践：从需求规格到 pytest 自动化

![tests](https://github.com/hellolt03/flaskr-testing/actions/workflows/test.yml/badge.svg)

对一个 Flask 博客应用完成完整的测试工程闭环：**逆向需求规格 → 设计 37 条用例 → pytest 自动化实现 → 缺陷记录 → 覆盖率度量**，并在其之上补充 13 条接口自动化用例，接入 GitHub Actions 持续验证。

---

## 项目介绍

[Flaskr](https://flask.palletsprojects.com/tutorial/) 是 Flask 官方教程里的示例应用：带用户认证的迷你博客，支持注册、登录、登出、帖子列表、发帖、编辑、删除，约 130 行 Python。

应用代码来自官方教程。**本仓库的主要产出是它之上的测试资产**：需求规格说明书、测试用例设计表、54 个自动化测试函数（41 个单测 + 13 个接口），以及在测试过程中定位的 5 个缺陷。

## 测试成果

| 指标 | 数值 |
|---|---|
| 测试用例 | 37 条设计用例（6 个模块）+ 13 条接口用例 |
| 自动化测试函数 | 54 个（单测层 41 + 接口层 13） |
| 语句覆盖率 | 100%（163 条语句，0 条未覆盖） |
| 执行结果 | 51 passed，3 xfailed，0 skipped，0 failed |
| 全量回归耗时 | 4.11 秒（GitHub Actions） |

## 目录结构

```
flaskr-testing/
├── flaskr/                     被测应用
│   ├── __init__.py             应用工厂
│   ├── auth.py                 注册 / 登录 / 登出
│   ├── blog.py                 列表 / 发帖 / 编辑 / 删除
│   ├── db.py                   数据库层与 init-db 命令
│   ├── schema.sql
│   └── templates/
├── tests/
│   ├── conftest.py             三个 fixture：临时库、测试客户端、CLI 运行器
│   ├── data.sql                预置测试数据（2 个用户 + 1 条帖子）
│   ├── test_auth_register.py   REG-01 ~ REG-07
│   ├── test_auth_login.py      LOG-01 ~ LOG-07
│   ├── test_blog_index.py      LST-01 ~ LST-06
│   ├── test_blog_create.py     CRT-01 ~ CRT-07
│   ├── test_blog_edit_delete.py EDT-01 ~ EDT-05、DEL-01 ~ DEL-05
│   ├── test_factory.py         应用工厂自检
│   ├── test_register.py        第一条手写用例（保留作起点）
│   ├── test_db_cli.py          CLI 命令自检
│   └── test_api_flaskr.py      接口自动化（13 条，真实 HTTP + 数据库校验）
├── docs/
│   ├── 需求规格说明书.md        8 项功能需求、30 条验收标准、12 处需求空白
│   └── 测试用例设计表.md        37 条用例 + 缺陷记录 + 覆盖率记录
├── postman/                    Postman 集合（YAML 文本，可版本管理）
│   ├── collections/flaskr-tutorial/   register / login / create / index
│   └── environments/flaskr-local.environment.yaml
└── .github/workflows/test.yml  CI：每次 push 自动起服务并跑全部测试
```

## 快速开始

Windows（PowerShell）：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e . pytest coverage requests
.\.venv\Scripts\python.exe -m flask --app flaskr init-db
.\.venv\Scripts\python.exe -m flask --app flaskr run --debug
```

打开 http://127.0.0.1:5000 。

macOS / Linux：

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e . pytest coverage requests
flask --app flaskr init-db
flask --app flaskr run --debug
```

## 运行测试

```powershell
.\.venv\Scripts\python.exe -m coverage run -m pytest -q
.\.venv\Scripts\python.exe -m coverage report -m --include="flaskr\*"
```

只看某一条用例：

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_blog_edit_delete.py -k edt02 -v
```

`tests/test_api_flaskr.py` 的 13 条用例打真实 HTTP，需要另开一个终端先启动服务，否则这 13 条会被**跳过**（skip，不报错）：

```powershell
# 终端 A
.\.venv\Scripts\python.exe -m flask --app flaskr run --port 5000

# 终端 B
.\.venv\Scripts\python.exe -m pytest tests/test_api_flaskr.py -v
```

## Postman 集合

手工探索层用，位置 `postman/collections/flaskr-tutorial/`，四个请求按顺序执行：`register → login → create → index`。

导入方式：Postman → `Import` → 选择 `postman/collections/flaskr-tutorial` 目录。

环境的 `baseUrl` **初始值是空的**（Postman 不会把本地填的值写进文件，避免把机器相关配置带到仓库里），导入后自己在 `flaskr-local` 环境里填 `http://127.0.0.1:5000`，否则 `{{baseUrl}}` 会被原样发出去。

用 Collection Runner 批量执行，预期 5 条断言全绿。**回归结论以 pytest 为准**——Postman 只能看响应文本，看不到数据库里存了什么。

## 发现的缺陷

| 编号 | 模块 | 问题 | 严重程度 | 状态 |
|---|---|---|---|---|
| BUG-01 | 注册 | 用户名无长度上限，200 字符可注册成功 | 一般 | 待修复 |
| BUG-02 | 发帖 | 标题无长度上限，500 字符可发帖成功 | 一般 | 待修复 |
| BUG-03 | 发帖 | 正文允许空字符串，`create` 只校验标题 | 轻微 | 待修复 |
| BUG-04 | 登出 | 登出只接受 GET，违反 HTTP 安全方法语义 | 建议 | 待修复 |
| BUG-05 | 命令行 | `init-db` 缺 `@with_appcontext`，`FlaskCliRunner` 调用抛上下文错误 | 轻微 | 已修复 |

前三条由 `xfail` 用例给出可复现证据，其余见 `docs/测试用例设计表.md` 第四节。

## 说明

**1. 用例与代码一一对应。**
37 条用例每条都有编号，每个测试函数的 docstring 第一行写明对应编号，`docs/测试用例设计表.md` 附录给出对照表。挂了能立刻定位是哪条用例。

**2. 权限用例必然双向断言。**
测越权不能只断言拿到 403，还要查库确认数据没被改动；测"看不到编辑链接"必须同时断言"能看到发帖入口"，否则页面整个没渲染也会通过。

**3. 用例之间零依赖。**
`app` fixture 为每个用例新建临时数据库、灌入 `data.sql`、结束后删除。单跑和全跑结果一致。

**4. 需求空白用 xfail 记录。**
需求没规定的行为（如用户名长度上限）不写成必然失败的用例，而是用 `@pytest.mark.xfail(reason="需求空白 U-01 ...")` 表达"期望如此但当前不满足"。套件保持全绿，同时缺口被永久记录。

**5. 接口层数据可重复、可清理。**
`test_api_flaskr.py` 每次用 `uuid` 生成唯一用户名与标题，会话结束时按名字精确删除（先删帖子、后删用户），跑多少遍都不污染数据库。CI 上服务不可用会直接判失败、本地则跳过，避免"13 条被跳过"伪装成绿色。

## 参考

- Flask 官方教程：https://flask.palletsprojects.com/tutorial/
- pytest 文档：https://docs.pytest.org/
