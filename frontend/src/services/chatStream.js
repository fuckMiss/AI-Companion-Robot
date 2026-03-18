/**
 * 流式聊天服务
 * 支持 SSE (Server-Sent Events) 和 WebSocket 两种模式
 */

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';
const WS_URL = import.meta.env.VITE_WS_URL || 'ws://localhost:8000';

/**
 * ============================================
 * 方式 1: SSE (Server-Sent Events) - HTTP 长连接流式
 * ============================================
 */

export class SSEChatService {
  /**
   * 发送消息并获取流式回复
   * @param {number} conversationId - 对话 ID
   * @param {string} messageContent - 消息内容
   * @param {Function} onChunk - 接收到文本块时的回调
   * @param {Function} onContextInfo - 接收到上下文信息时的回调
   * @param {Function} onSummary - 生成摘要时的回调
   * @param {Function} onComplete - 消息完成时的回调
   * @param {Function} onError - 出错时的回调
   * @param {string} token - 认证令牌
   * @returns {AbortController} 用于中途取消的控制器
   */
  static async sendMessageStream(
    conversationId,
    messageContent,
    { onChunk, onContextInfo, onSummary, onComplete, onError },
    token
  ) {
    const controller = new AbortController();

    try {
      const response = await fetch(
        `${API_URL}/api/chat/${conversationId}/message`,
        {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'Authorization': `Bearer ${token}`,
          },
          body: JSON.stringify({ content: messageContent }),
          signal: controller.signal,
        }
      );

      if (!response.ok) {
        throw new Error(`HTTP Error: ${response.status}`);
      }

      // 读取 SSE 流
      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = '';

      while (true) {
        const { done, value } = await reader.read();

        if (done) {
          // 处理最后的缓冲区
          if (buffer.trim()) {
            const event = SSEChatService.parseSSEMessage(buffer);
            if (event) {
              SSEChatService.handleSSEEvent(event, {
                onChunk,
                onContextInfo,
                onSummary,
                onComplete,
              });
            }
          }
          break;
        }

        buffer += decoder.decode(value);
        const lines = buffer.split('\n\n');

        // 处理完整的 SSE 消息（两个换行符分隔）
        for (let i = 0; i < lines.length - 1; i++) {
          const event = SSEChatService.parseSSEMessage(lines[i]);
          if (event) {
            SSEChatService.handleSSEEvent(event, {
              onChunk,
              onContextInfo,
              onSummary,
              onComplete,
            });
          }
        }

        // 保留未完成的数据在缓冲区
        buffer = lines[lines.length - 1];
      }

      if (onComplete) {
        onComplete();
      }
    } catch (error) {
      if (error.name === 'AbortError') {
        console.log('请求已取消');
      } else {
        console.error('SSE 错误:', error);
        if (onError) {
          onError(error);
        }
      }
    }

    return controller;
  }

  /**
   * 解析 SSE 消息
   */
  static parseSSEMessage(line) {
    if (!line.startsWith('data: ')) {
      return null;
    }

    try {
      const data = JSON.parse(line.slice(6));
      return data;
    } catch (e) {
      console.error('解析 SSE 数据失败:', e);
      return null;
    }
  }

  /**
   * 处理 SSE 事件
   */
  static handleSSEEvent(event, callbacks) {
    switch (event.type) {
      case 'context_info':
        if (callbacks.onContextInfo) {
          callbacks.onContextInfo(event.data);
        }
        break;

      case 'content_chunk':
        if (callbacks.onChunk) {
          callbacks.onChunk(event.content);
        }
        break;

      case 'summary_generated':
        if (callbacks.onSummary) {
          callbacks.onSummary(event);
        }
        break;

      case 'message_complete':
        if (callbacks.onComplete) {
          callbacks.onComplete();
        }
        break;

      case 'error':
        console.error('服务器错误:', event.content);
        break;

      default:
        console.log('未知事件类型:', event.type);
    }
  }
}

/**
 * ============================================
 * 方式 2: WebSocket - 双向全双工流式
 * ============================================
 */

export class WebSocketChatService {
  constructor(token) {
    this.token = token;
    this.ws = null;
    this.conversationId = null;
    this.isConnected = false;
    this.messageQueue = [];
    this.reconnectAttempts = 0;
    this.maxReconnectAttempts = 5;
  }

  /**
   * 连接到 WebSocket
   */
  connect(conversationId, onOpen, onError) {
    this.conversationId = conversationId;

    return new Promise((resolve, reject) => {
      try {
        const url = `${WS_URL}/ws/chat/${conversationId}?token=${this.token}`;
        this.ws = new WebSocket(url);

        this.ws.onopen = () => {
          console.log('WebSocket 已连接');
          this.isConnected = true;
          this.reconnectAttempts = 0;

          // 发送待处理的消息
          while (this.messageQueue.length > 0) {
            const msg = this.messageQueue.shift();
            this.ws.send(msg);
          }

          if (onOpen) onOpen();
          resolve();
        };

        this.ws.onmessage = (event) => {
          // 由调用者的事件监听器处理
        };

        this.ws.onerror = (error) => {
          console.error('WebSocket 错误:', error);
          this.isConnected = false;
          if (onError) onError(error);
          reject(error);
        };

        this.ws.onclose = () => {
          console.log('WebSocket 已断开');
          this.isConnected = false;
          // 可选：实现自动重连
          this.attemptReconnect(conversationId, onOpen, onError);
        };
      } catch (error) {
        reject(error);
      }
    });
  }

  /**
   * 发送消息
   */
  sendMessage(content) {
    if (!this.isConnected || !this.ws) {
      // 如果未连接，将消息加入队列
      this.messageQueue.push(JSON.stringify({ content }));
      return;
    }

    this.ws.send(JSON.stringify({ content }));
  }

  /**
   * 注册事件监听器
   */
  onMessage(callback) {
    if (this.ws) {
      this.ws.onmessage = (event) => {
        try {
          const message = JSON.parse(event.data);
          callback(message);
        } catch (e) {
          console.error('解析 WebSocket 消息失败:', e);
        }
      };
    }
  }

  /**
   * 断开连接
   */
  disconnect() {
    if (this.ws) {
      this.ws.close();
      this.isConnected = false;
    }
  }

  /**
   * 尝试重新连接
   */
  attemptReconnect(conversationId, onOpen, onError) {
    if (this.reconnectAttempts < this.maxReconnectAttempts) {
      this.reconnectAttempts++;
      const delay = Math.pow(2, this.reconnectAttempts) * 1000; // 指数退避

      console.log(`将在 ${delay}ms 后尝试重新连接...`);
      setTimeout(() => {
        this.connect(conversationId, onOpen, onError).catch(console.error);
      }, delay);
    } else {
      console.error('无法连接 WebSocket，已达到最大重试次数');
    }
  }
}

/**
 * ============================================
 * 通用聊天管理器
 * ============================================
 */

export class ChatStreamManager {
  constructor(token) {
    this.token = token;
    this.currentAbortController = null;
    this.wsService = null;
    this.mode = 'sse'; // 'sse' 或 'websocket'
  }

  /**
   * 使用 SSE 发送消息
   */
  async sendViaSSE(
    conversationId,
    content,
    callbacks
  ) {
    // 取消前一个请求（如有）
    if (this.currentAbortController) {
      this.currentAbortController.abort();
    }

    this.currentAbortController = await SSEChatService.sendMessageStream(
      conversationId,
      content,
      callbacks,
      this.token
    );

    this.mode = 'sse';
  }

  /**
   * 使用 WebSocket 发送消息
   */
  async initWebSocket(conversationId, callbacks) {
    if (!this.wsService) {
      this.wsService = new WebSocketChatService(this.token);

      await this.wsService.connect(
        conversationId,
        () => {
          console.log('WebSocket 已连接');
        },
        (error) => {
          console.error('WebSocket 连接失败:', error);
          if (callbacks.onError) {
            callbacks.onError(error);
          }
        }
      );

      // 注册消息处理器
      this.wsService.onMessage((message) => {
        this.handleWebSocketMessage(message, callbacks);
      });
    }

    this.mode = 'websocket';
    return this.wsService;
  }

  /**
   * 处理 WebSocket 消息
   */
  handleWebSocketMessage(message, callbacks) {
    switch (message.type) {
      case 'context_info':
        if (callbacks.onContextInfo) {
          callbacks.onContextInfo(message.data);
        }
        break;

      case 'user_message':
      case 'assistant_message_chunk':
        if (callbacks.onChunk) {
          callbacks.onChunk(message.content);
        }
        break;

      case 'assistant_message_complete':
        if (callbacks.onComplete) {
          callbacks.onComplete();
        }
        break;

      case 'memory_summarized':
        if (callbacks.onSummary) {
          callbacks.onSummary(message);
        }
        break;

      case 'error':
        if (callbacks.onError) {
          callbacks.onError(new Error(message.content));
        }
        break;
    }
  }

  /**
   * 通用发送方法
   */
  async send(
    conversationId,
    content,
    callbacks = {},
    useWebSocket = false
  ) {
    if (useWebSocket && this.mode === 'sse') {
      // 初始化 WebSocket
      const ws = await this.initWebSocket(conversationId, callbacks);
      ws.sendMessage(content);
    } else if (!useWebSocket && this.mode === 'websocket') {
      // 使用 SSE
      await this.sendViaSSE(conversationId, content, callbacks);
    } else if (this.mode === 'websocket') {
      this.wsService.sendMessage(content);
    } else {
      await this.sendViaSSE(conversationId, content, callbacks);
    }
  }

  /**
   * 取消当前请求（仅 SSE）
   */
  cancel() {
    if (this.currentAbortController) {
      this.currentAbortController.abort();
    }
  }

  /**
   * 断开 WebSocket 连接
   */
  disconnect() {
    if (this.wsService) {
      this.wsService.disconnect();
    }
  }
}

/**
 * ============================================
 * React Hook 示例
 * ============================================
 */

/**
 * useStreamChat - React Hook
 * 
 * @example
 * const {
 *   messages,
 *   isLoading,
 *   sendMessage,
 *   cancel,
 *   contextInfo,
 * } = useStreamChat(conversationId, authToken);
 * 
 * await sendMessage('你好');
 */
export function useStreamChat(conversationId, token, useWebSocket = false) {
  const [messages, setMessages] = React.useState([]);
  const [isLoading, setIsLoading] = React.useState(false);
  const [contextInfo, setContextInfo] = React.useState(null);
  const managerRef = React.useRef(new ChatStreamManager(token));

  React.useEffect(() => {
    if (useWebSocket) {
      // 初始化 WebSocket
      managerRef.current
        .initWebSocket(conversationId, {
          onChunk: (content) => {
            setMessages((prev) => {
              const last = prev[prev.length - 1];
              if (last && last.role === 'assistant' && !last.complete) {
                return [
                  ...prev.slice(0, -1),
                  { ...last, content: last.content + content },
                ];
              }
              return [...prev, { role: 'assistant', content, complete: false }];
            });
          },
          onComplete: () => {
            setMessages((prev) => {
              const last = prev[prev.length - 1];
              if (last && last.role === 'assistant') {
                return [
                  ...prev.slice(0, -1),
                  { ...last, complete: true },
                ];
              }
              return prev;
            });
            setIsLoading(false);
          },
          onContextInfo: (info) => {
            setContextInfo(info);
          },
        })
        .catch(console.error);
    }

    return () => {
      if (useWebSocket) {
        managerRef.current.disconnect();
      }
    };
  }, [conversationId, token, useWebSocket]);

  const sendMessage = async (content) => {
    setIsLoading(true);
    setMessages((prev) => [...prev, { role: 'user', content }]);

    try {
      await managerRef.current.send(
        conversationId,
        content,
        {
          onChunk: (chunk) => {
            setMessages((prev) => {
              const last = prev[prev.length - 1];
              if (last && last.role === 'assistant' && !last.complete) {
                return [
                  ...prev.slice(0, -1),
                  { ...last, content: last.content + chunk },
                ];
              }
              return [...prev, { role: 'assistant', content: chunk, complete: false }];
            });
          },
          onComplete: () => {
            setMessages((prev) => {
              const last = prev[prev.length - 1];
              if (last && last.role === 'assistant') {
                return [
                  ...prev.slice(0, -1),
                  { ...last, complete: true },
                ];
              }
              return prev;
            });
            setIsLoading(false);
          },
          onContextInfo: (info) => {
            setContextInfo(info);
          },
          onError: (error) => {
            console.error('发送消息失败:', error);
            setIsLoading(false);
          },
        },
        useWebSocket
      );
    } catch (error) {
      console.error('发送消息错误:', error);
      setIsLoading(false);
    }
  };

  const cancel = () => {
    managerRef.current.cancel();
    setIsLoading(false);
  };

  return {
    messages,
    isLoading,
    sendMessage,
    cancel,
    contextInfo,
  };
}
