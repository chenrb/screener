#!/bin/bash
# 重启服务
cd frontend && npm run build && cd ..
systemctl --user restart mystock
