# 会员空间平台 · 前端 CI（工单 S2-INFRA-013）

一个可直接跑通的 GitHub Actions 前端 CI 示例仓库：两个作业、两个最小示例工程（React + TypeScript + TDesign 工作台，微信原生 + TypeScript + TDesign 小程序），四类按预期成功/失败的运行证据。

## 目录

```
.github/workflows/frontend-ci.yml   # 唯一工作流：web / miniprogram 两个作业
web/                                # 工作台示例工程（React 18 + TypeScript + TDesign + Vite + Vitest）
  src/App.tsx                       # 一个页面：KPI 卡片 + 会员列表 + 搜索
  src/lib/workbench.ts              # 纯逻辑（筛选、KPI 汇总、续费文案），未来替换为接口数据
  scripts/check-bundle-size.mjs     # 主包体积门禁：逐个打印 chunk，超 BUNDLE_MAX_KB 失败
miniprogram/                        # 小程序示例工程（微信原生 + TypeScript + TDesign 小程序组件）
  pages/index/                      # 一个页面：会员列表 + 搜索 + 刷新
  scripts/check-appid.mjs           # appid 占位校验：非占位值直接失败
  project.config.json               # appid 固定为占位值 wx0000000000000000
tests/                              # pytest：工作流契约、门禁脚本、本机等价复跑、CI 运行证据
evidence/                           # tests.txt、ci-runs.json、运行日志、运行截图
tools/collect-ci-evidence.py        # 用 gh CLI 采集运行结论与关键日志，生成 ci-runs.json
```

## 工作流做了什么

| 作业 | 触发路径 | 步骤（按序） | 失败条件 |
|---|---|---|---|
| `web` | `web/**`、工作流文件本身 | 安装依赖 → `pnpm lint`（ESLint）→ `pnpm typecheck`（tsc --noEmit）→ `pnpm run test --run`（Vitest）→ `pnpm build`（Vite）→ 主包体积门禁 → 上传 `web/dist` artifact | ESLint 报错、tsc 报错、用例失败、构建失败、主包超过 `BUNDLE_MAX_KB`、artifact 为空 |
| `miniprogram` | `miniprogram/**`、工作流文件本身 | 安装依赖 → `pnpm typecheck`（tsc --noEmit）→ `pnpm lint`（ESLint）→ appid 占位校验 | TS 报错、ESLint 报错、`project.config.json` 的 appid 不是占位值 |

其他约束：

- `permissions: contents: read`，工作流与两个作业都不额外放开权限。
- 第三方 action 全部固定到 40 位提交 SHA（`actions/checkout`、`pnpm/action-setup`、`actions/setup-node`、`actions/upload-artifact`），升级方法见下文。
- `concurrency.group: frontend-ci-${{ github.ref }}` + `cancel-in-progress: true`：同分支新提交取消旧运行。
- 路径过滤按作业生效：每个作业先跑「路径过滤」步骤，用 `git diff` 判断本作业目录是否有变更，后续步骤用 `if: steps.filter.outputs.changed == 'true'` 门控。没有相关变更时作业绿、步骤跳过，不会因为无关改动误报失败。
- 日志里不打印环境变量：不调用 `printenv`、`env`、`set -x`，不 `cat .env`，也不把 `secrets` 回显到日志；门禁脚本只打印体积数字与 appid 是否占位。

## 本地复跑

```bash
# 工作台：Lint / Typecheck / 单测 / 构建 / 体积门禁
cd web
pnpm install --frozen-lockfile
pnpm lint
pnpm typecheck
pnpm run test --run
pnpm build
pnpm bundle:check              # 等价于 node scripts/check-bundle-size.mjs dist

# 小程序：Typecheck / Lint / appid 占位校验
cd ../miniprogram
pnpm install --frozen-lockfile
pnpm typecheck
pnpm lint
pnpm check:appid

# 工作流契约 + 门禁脚本 + 真实运行证据
cd ..
python -m pytest
```

说明：CI 里的 Vitest 步骤写成 `pnpm run test --run`。`pnpm test --run` 会被 pnpm 自己当成 `--run` 选项而直接报 `ERROR Unknown option: 'run'`（pnpm 9/10 均如此，本仓库实测），`pnpm run test --run` 才是把 `--run` 透传给 vitest 的等价写法。

## 调整主包体积阈值

阈值来自工作流变量 `BUNDLE_MAX_KB`，默认 800（KB）：

```yaml
env:
  BUNDLE_MAX_KB: ${{ github.event.inputs.bundle_max_kb || '800' }}
```

三种调整方式：

1. 长期调整：改 `.github/workflows/frontend-ci.yml` 里 `web` 作业 `env.BUNDLE_MAX_KB` 的默认值 `'800'`（提交后即生效）。
2. 单次验证：`gh workflow run frontend-ci.yml --ref main -f bundle_max_kb=100`，只影响这一次运行。
3. 门禁脚本也可单独跑：`BUNDLE_MAX_KB=600 node web/scripts/check-bundle-size.mjs web/dist`。

「主包」= `dist/index.html` 首屏引用的全部 JS + CSS 之和（未压缩体积，和 Vite 构建输出一致）；脚本同时降序列出全部产物，便于定位哪个 chunk 变大。超过阈值时输出示例：

```
::error::主包体积 296.0 KB 超过阈值 100 KB
实际体积：296.0 KB（阈值 100 KB，超出 196.0 KB）
```

## appid 只从发布流程注入

仓库内 `miniprogram/project.config.json` 的 `appid` 必须是占位值 `wx0000000000000000`。真实 appid 不落仓库：发布流程（`release-miniprogram`，另行立项）在构建时用 `wx0000000000000000` → 真实值的替换步骤写入临时产物，再上传微信后台。`pnpm check:appid` 只要发现非占位值就退出码 1，并打印检测到的值。

## 故意制造失败（复现验收项 2/3/4）

```bash
# 验收项 2：类型错误 → web 作业在 Typecheck 步骤失败
git checkout -b demo/type-error && echo "export const bad: number = 'three';" > web/src/bad-type.ts
git commit -am "demo: inject type error" && git push -u origin demo/type-error
gh workflow run frontend-ci.yml --ref demo/type-error

# 验收项 3：主包超阈值 → web 作业在体积门禁失败并打印实际体积
gh workflow run frontend-ci.yml --ref main -f bundle_max_kb=100

# 验收项 4：非占位 appid → miniprogram 作业在 appid 校验步骤失败
git checkout -b demo/appid-real && sed -i 's/wx0000000000000000/wx1234567890abcdef/' miniprogram/project.config.json
git commit -am "demo: real appid in repo" && git push -u origin demo/appid-real
gh workflow run frontend-ci.yml --ref demo/appid-real
```

## 证据

- `evidence/ci-runs.json`：四次真实运行的 run id、URL、结论、失败步骤与关键日志行（`tools/collect-ci-evidence.py` 生成）。
- `evidence/screenshots/*.png`：对应运行的页面截图。
- `evidence/tests.txt`：`python -m pytest` 末行与本地复跑输出。

## 升级固定 SHA

```bash
gh api repos/actions/checkout/git/ref/tags/v4 --jq '.object.sha'
gh api repos/actions/setup-node/git/ref/tags/v4 --jq '.object.sha'
gh api repos/pnpm/action-setup/git/ref/tags/v4 --jq '.object.sha'
gh api repos/actions/upload-artifact/git/ref/tags/v4 --jq '.object.sha'
```

把输出替换到 `uses:` 后面，并在同一行注释版本号。tag 若指向 annotated tag，需要再用 `gh api repos/<owner>/<repo>/git/tags/<sha> --jq '.object.sha'` 解引用到 commit。

## 对接点与边界

- 工作台数据：`web/src/lib/workbench.ts` 里的 `MEMBERS` 是虚构测试数据；接会员数据中台时替换为 API 客户端即可，页面与门禁无需改动。
- 小程序接口基址：`miniprogram/app.ts` 的 `globalData.apiBaseUrl` 留空，由发布流程注入；仓库不写死环境地址。
- 本单不含：真实腾讯云/微信开发者工具登录态、小程序上传发布、CDN 部署、监控告警。CI 只在 GitHub Actions 上构建与校验。
- 仅使用虚构会员企业，不出现客户名称与真实个人信息。
