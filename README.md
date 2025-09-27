# 成绩发布系统（MVP）

一个可运行的最小可行版本：
- ✅ Excel 导入学生与成绩（含动态科目列）
- ✅ 生成每位学生的**HTML成绩单**（可用于门户预览与邮件正文）
- ✅ 班主任门户：登录、查看我的班级、查看学生成绩单、标记查阅
- ✅ 批量发送到班主任邮箱（每个学生一封），邮件正文嵌入成绩与链接
- ✅ SQLite 本地数据库，开箱即用

> 该版本为教学/演示用，尚未包含完整的安全与异步能力（如 Celery、RBAC 细粒度权限、PDF 导出等）。

## 运行步骤

1) 创建并激活虚拟环境（推荐）
```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
```

2) 安装依赖
```bash
pip install -r requirements.txt
```

3) 配置环境变量（复制 `.env.example` 为 `.env` 并填写 SMTP 配置与管理密码）
```bash
cp .env.example .env
```

4) 启动服务
```bash
cd backend
uvicorn app:app --reload
```
服务启动后访问：
- 教师门户登录页：`http://127.0.0.1:8000/portal/login`
- 示例 API 文档（Swagger）：`http://127.0.0.1:8000/docs`

## 导入 Excel
- 模板字段（必填）：`学号, 姓名, 班级, 班主任姓名, 班主任邮箱, 学期`
- 其他任意列均视为**科目**，系统会自动识别并入库。
- 上传接口：`POST /imports/upload`（multipart form，字段名：`file`）

## 生成与发送
1) 导入成功后，先调用：
```
POST /report-cards/generate?batch_id=<导入批次ID>
```
将为该批次所有学生生成 HTML 成绩单。

2) 发送邮件（每个学生对应班主任一封）：
```
POST /jobs/send?batch_id=<导入批次ID>
```

## 教师门户
- 登录：用 `.env` 中配置的**初始教师**或通过导入 Excel 自动创建的教师（首次密码默认 `teacher123`）。
- 登录后可查看“我的班级”与“本班学生成绩单”，并进行“查阅确认”。

## 已知限制 / 下一步
- PDF 导出：可用 WeasyPrint / Headless Chrome 在后续版本加入。
- 异步与回执：建议引入 Celery + Redis，并接入第三方邮件服务回执。
- 更正工作流：本 MVP 仅包含“查阅确认”，可依规划扩展 `corrections` 表与审核流。

---
版权所有 © 2025
