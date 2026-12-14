# NL2Analysis Agent

把中文业务问题转成 PostgreSQL 查询，并流式返回分析。FastAPI 暴露 SSE 接口，LangGraph 编排 Schema 检索、SQL 生成、查询与统计分析，Redis 按请求中的 `user_id` 和 `session_id` 存储会话。

## 本地演示

在项目根目录复制 `.env.example` 为 `.env`。PowerShell 命令如下。在 Bash 中可用 `cp .env.example .env`。

```powershell
Copy-Item .env.example .env
docker compose up -d --build --wait
curl.exe http://127.0.0.1:23010/health
docker compose exec -T agent-api python -m app.utils.db_tool
```

Compose 会从源码构建 API，启动 Redis 和 PostgreSQL，并在首次创建数据库卷时导入 6 条虚构订单。`/health` 仅检查 API 是否响应，最后一条命令通过只读账号运行数据库查询。两项检查均可在未配置模型时执行。

## 问答接口

使用 OpenAI 时，在 `.env` 设置 `OPENAI_API_KEY` 和 `EMBEDDING_API_KEY`。使用 OpenAI 兼容服务时，对应设置 `BASE_URL`、`LLM_MODEL`、`EMBEDDING_BASE_URL`、`EMBEDDING_MODEL` 和服务要求的密钥。更新 `.env` 后运行 `docker compose up -d --wait` 使配置生效。

```bash
curl -N http://127.0.0.1:23010/nl2analysis/stream \
  -H 'Content-Type: application/json' \
  -d '{"user_id":"demo","session_id":"orders-demo","query":"按状态汇总订单金额，返回每种状态的金额合计"}'
```

该示例的预期订单金额合计为 `paid = 405.50`、`cancelled = 100.50`、`pending = 99.00`。可用返回的查询数据核对分析。

## 运行边界

- 数据库路径仅接受一条 PostgreSQL 只读查询。在只读事务中执行，单条数据库语句超时为 5 秒。结果超过 500 行时中止分析并提示缩小范围。全量汇总应在 SQL 内使用 `GROUP BY` 等聚合。
- 分析提示会将最多 20 行查询结果发送给配置的模型服务。演示使用虚构数据，接入实际数据时应通过授权视图限制可发送的字段。
- 演示数据库账号仅具备样例表的读取权限，Compose 仅向本机暴露 API 端口。接入实际数据时，为查询账号授予必要视图或表的读取权限。
- 本机演示可保持 `API_TOKENS` 为空。服务接入受信任的 HTTPS 入口时，在 `.env` 设置 `API_TOKENS` 为用户 ID 到独立 Bearer 密钥的 JSON 对象。可用 `python -c "import secrets; print(secrets.token_hex(32))"` 生成每个用户的密钥。认证开启后，密钥只能访问其绑定 `user_id` 的会话；查询仍使用部署的数据库只读角色。需要按用户区分数据库行或表时，应以独立授权视图和数据库角色划分部署。

## 固定题集评测

`demo/eval_cases.json` 包含 32 道结果题和 2 项认证检查，覆盖聚合、时间范围、连接、空结果和会话归属。数据包含订单与客户两张虚构表。若已有旧版演示数据库卷，可用新的 Compose 项目名启动一套独立演示数据库，例如 `docker compose -p nl2analysis-eval up -d --build --wait`。使用不同的 `API_PORT` 可以并行保留两套服务。

```bash
poetry run python demo/evaluate.py --label 'gpt-4.1-mini / local-demo' --output evaluation-result.json
```

开启 `API_TOKENS` 后，向评测进程提供同一用户的 `NL2_EVAL_TOKEN`，并加入 `--user <用户ID> --include-auth`。报告分别记录 SQL 是否返回数据、查询结果是否正确、分析是否结束，以及成功结束请求的 P50/P95 耗时。默认对结果按行做多重集合比较，显式要求排序的题会检查行顺序。评测只发送题面，参考 SQL 与预期结果留在本地评分端。

## 本地测试

```bash
poetry install --no-root
poetry run python -m unittest discover -s tests
```

这些测试覆盖 SQL 校验、数据库执行参数和 API 行为，可在无数据库、Redis 和模型凭据时运行。
