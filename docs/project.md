## 项目说明
这个项目是一个discord小程序：Secret Hitler 小游戏

client中是前端
server是后端

项目图片资源放在assets/imgs中

## Server系统说明
Server中 系统： 
gateway： 网关，负责接收和转发所有的客户端的程序。 协议有两种：https 和 websocket。 
login：负责登录，登录校验功能。没有注册功能，所有的discord用户都可以使用。
lobby：负责大厅，创建房间，房间管理功能。
gameCore:  负责游戏的GameRule部分。 主要负责游戏中的逻辑。游戏中通信方式是websocket

## 游戏规则
游戏规则详情请见docs/Secret_hitler_rules_CN.md




## 实现说明
- 后端：Python + FastAPI，单进程，gateway / login / lobby / game_core 为独立模块（`server/app/`）。
  - HTTP：`/api/health`、`/api/config`、`/api/auth/discord`、`/api/auth/dev`、`/api/auth/me`、`/api/games`、`/api/lobby/rooms`
  - WebSocket：`/api/ws?token=...`，大厅和游戏内的实时消息都走这里。
- 前端：Vite + React + TypeScript（`client/src/`）。
- 规则按官方规则实现：处决不公开身份、每名玩家只能被调查一次、5 张法西斯政策后解锁否决权。

启动、测试、部署方法见根目录 `README.md`，完整说明见 `docs/系统运行说明.md`。
