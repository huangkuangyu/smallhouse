@echo off
echo 智能对话辅助驾驶系统启动脚本
echo ======================================

echo 1. 启动后端服务...
start cmd /k "cd /d D:\voiceApp\backend && pip install -r requirements.txt && python main.py"

echo 2. 启动前端服务...
start cmd /k "cd /d D:\voiceApp\frontend && npm install && npm run dev"

echo 3. 请先执行backend/init.sql脚本初始化MySQL数据库
echo 4. 修改backend/.env中的数据库连接配置为你本地的MySQL配置
echo 5. 前端访问地址：http://localhost:3000
echo 6. 后端接口地址：http://localhost:8000
pause
