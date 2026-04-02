#!/bin/bash
# 启动服务
cd frontend && npm run build && cd ..
systemctl --user start mystock
