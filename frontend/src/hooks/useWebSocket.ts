// WebSocket 进度推送 Hook
import { useEffect, useState, useCallback, useRef } from 'react';
import type { ProgressMessage } from '../types/sync';

const WS_URL = '/api/v1/ws/sync-progress';

export function useSyncProgress() {
  const [progress, setProgress] = useState<Map<string, ProgressMessage>>(new Map());
  const [isConnected, setIsConnected] = useState(false);
  const wsRef = useRef<WebSocket | null>(null);

  useEffect(() => {
    // 使用相对路径，Vite 代理会处理
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${protocol}//${window.location.host}${WS_URL}`;

    const ws = new WebSocket(wsUrl);
    wsRef.current = ws;

    ws.onopen = () => {
      setIsConnected(true);
      console.log('WebSocket 已连接');
    };

    ws.onmessage = (event) => {
      try {
        const data: ProgressMessage = JSON.parse(event.data);
        setProgress((prev) => {
          const newMap = new Map(prev);
          newMap.set(data.task_id, data);
          return newMap;
        });
      } catch (e) {
        console.error('解析 WebSocket 消息失败:', e);
      }
    };

    ws.onclose = () => {
      setIsConnected(false);
      console.log('WebSocket 已断开');
    };

    ws.onerror = (error) => {
      console.error('WebSocket 错误:', error);
    };

    return () => {
      ws.close();
    };
  }, []);

  // 取消任务
  const cancelTask = useCallback((taskId: string) => {
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({
        action: 'cancel',
        task_id: taskId,
      }));
    }
  }, []);

  // 发送心跳
  const ping = useCallback(() => {
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ action: 'ping' }));
    }
  }, []);

  return {
    progress,
    isConnected,
    cancelTask,
    ping,
  };
}
