/**
 * 流式聊天组件示例
 * 展示如何使用 SSE 和 WebSocket 进行流式对话
 */

import React, { useState, useRef, useEffect } from 'react';
import { ChatStreamManager, SSEChatService, WebSocketChatService } from '../services/chatStream';
import './StreamChatExample.css';

export function StreamChatExample({ conversationId, token }) {
  // 状态管理
  const [messages, setMessages] = useState([]);
  const [inputValue, setInputValue] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [mode, setMode] = useState('sse'); // 'sse' 或 'websocket'
  const [contextInfo, setContextInfo] = useState(null);
  const [showContextInfo, setShowContextInfo] = useState(true);

  // 引用
  const managerRef = useRef(null);
  const messagesEndRef = useRef(null);
  const abortControllerRef = useRef(null);

  // 初始化聊天管理器
  useEffect(() => {
    managerRef.current = new ChatStreamManager(token);

    // 如果使用 WebSocket，先初始化连接
    if (mode === 'websocket') {
      managerRef.current
        .initWebSocket(conversationId, {
          onChunk: handleChunk,
          onComplete: handleComplete,
          onContextInfo: handleContextInfo,
          onError: handleError,
        })
        .catch(console.error);
    }

    return () => {
      if (mode === 'websocket') {
        managerRef.current?.disconnect();
      }
    };
  }, [conversationId, token, mode]);

  // 自动滚动到底部
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  /**
   * 处理接收到的文本块
   */
  const handleChunk = (content) => {
    setMessages((prev) => {
      const newMessages = [...prev];
      const last = newMessages[newMessages.length - 1];

      if (last && last.role === 'assistant' && last.isStreaming) {
        // 追加到最后一条消息
        last.content += content;
      } else {
        // 创建新的消息
        newMessages.push({
          id: Date.now(),
          role: 'assistant',
          content: content,
          isStreaming: true,
        });
      }

      return newMessages;
    });
  };

  /**
   * 处理消息完成
   */
  const handleComplete = () => {
    setMessages((prev) => {
      const newMessages = [...prev];
      const last = newMessages[newMessages.length - 1];
      if (last && last.role === 'assistant') {
        last.isStreaming = false;
        last.complete = true;
      }
      return newMessages;
    });

    setIsLoading(false);
  };

  /**
   * 处理上下文信息
   */
  const handleContextInfo = (info) => {
    setContextInfo(info);
  };

  /**
   * 处理错误
   */
  const handleError = (error) => {
    console.error('消息错误:', error);
    setMessages((prev) => [
      ...prev,
      {
        id: Date.now(),
        role: 'system',
        content: `错误: ${error.message}`,
        isError: true,
      },
    ]);
    setIsLoading(false);
  };

  /**
   * 发送消息
   */
  const handleSendMessage = async (e) => {
    e.preventDefault();

    if (!inputValue.trim() || isLoading) {
      return;
    }

    const userMessage = inputValue.trim();
    setInputValue('');

    // 添加用户消息
    setMessages((prev) => [
      ...prev,
      {
        id: Date.now(),
        role: 'user',
        content: userMessage,
        complete: true,
      },
    ]);

    setIsLoading(true);
    setContextInfo(null);

    try {
      if (mode === 'websocket') {
        // WebSocket 模式：直接发送
        managerRef.current.wsService.sendMessage(userMessage);
      } else {
        // SSE 模式：创建新请求
        abortControllerRef.current = await SSEChatService.sendMessageStream(
          conversationId,
          userMessage,
          {
            onChunk: handleChunk,
            onContextInfo: handleContextInfo,
            onComplete: handleComplete,
            onError: handleError,
          },
          token
        );
      }
    } catch (error) {
      console.error('发送消息失败:', error);
      handleError(error);
    }
  };

  /**
   * 取消当前请求
   */
  const handleCancel = () => {
    if (mode === 'sse' && abortControllerRef.current) {
      abortControllerRef.current.abort();
    }
    setIsLoading(false);
  };

  /**
   * 切换模式
   */
  const handleModeChange = (newMode) => {
    if (isLoading) {
      alert('请等待当前消息完成后再切换模式');
      return;
    }
    setMode(newMode);
    setMessages([]);
    setContextInfo(null);
  };

  return (
    <div className="stream-chat-container">
      {/* 头部 */}
      <div className="chat-header">
        <h2>AI 流式聊天演示</h2>
        <div className="mode-selector">
          <button
            className={`mode-btn ${mode === 'sse' ? 'active' : ''}`}
            onClick={() => handleModeChange('sse')}
            disabled={isLoading}
          >
            SSE (HTTP 流式)
          </button>
          <button
            className={`mode-btn ${mode === 'websocket' ? 'active' : ''}`}
            onClick={() => handleModeChange('websocket')}
            disabled={isLoading}
          >
            WebSocket
          </button>
        </div>
      </div>

      {/* 上下文信息面板 */}
      {showContextInfo && contextInfo && (
        <div className="context-info-panel">
          <div className="context-info-row">
            <span className="label">系统提示词:</span>
            <span className="value">
              {contextInfo.system_prompt_set ? '✓ 已设置' : '✗ 未设置'}
            </span>
          </div>
          <div className="context-info-row">
            <span className="label">长期记忆摘要:</span>
            <span className="value">
              {contextInfo.long_term_summary_used ? '✓ 已使用' : '✗ 未使用'}
            </span>
          </div>
          <div className="context-info-row">
            <span className="label">短期消息数:</span>
            <span className="value">{contextInfo.short_term_messages_count}</span>
          </div>
          <div className="context-info-row">
            <span className="label">总 Token 数:</span>
            <span className="value">{contextInfo.total_tokens_estimate}</span>
          </div>
        </div>
      )}

      {/* 消息区域 */}
      <div className="messages-container">
        {messages.length === 0 ? (
          <div className="empty-state">
            <p>开始对话吧！</p>
            <p className="hint">
              {mode === 'sse'
                ? '使用 HTTP Server-Sent Events 获取流式回复'
                : '使用 WebSocket 双向通信'}
            </p>
          </div>
        ) : (
          messages.map((msg) => (
            <div key={msg.id} className={`message message-${msg.role}`}>
              <div className="message-avatar">
                {msg.role === 'user' ? '👤' : msg.isError ? '⚠️' : '🤖'}
              </div>
              <div className="message-content">
                <div className="message-text">{msg.content}</div>
                {msg.isStreaming && (
                  <div className="streaming-indicator">
                    <span className="dot"></span>
                    <span className="dot"></span>
                    <span className="dot"></span>
                  </div>
                )}
              </div>
            </div>
          ))
        )}
        <div ref={messagesEndRef} />
      </div>

      {/* 输入区域 */}
      <div className="input-area">
        <form onSubmit={handleSendMessage} className="message-form">
          <textarea
            value={inputValue}
            onChange={(e) => setInputValue(e.target.value)}
            placeholder="输入消息..."
            disabled={isLoading}
            rows={3}
            className="message-input"
          />
          <div className="button-group">
            {isLoading ? (
              <button
                type="button"
                onClick={handleCancel}
                className="btn btn-cancel"
              >
                取消
              </button>
            ) : (
              <button type="submit" className="btn btn-send" disabled={!inputValue.trim()}>
                发送
              </button>
            )}
            <button
              type="button"
              onClick={() => setShowContextInfo(!showContextInfo)}
              className="btn btn-info"
              title="切换上下文信息显示"
            >
              {showContextInfo ? '隐藏' : '显示'}信息
            </button>
          </div>
        </form>
        {isLoading && (
          <div className="loading-indicator">
            正在连接 Claude 流式 API... (当前模式: {mode.toUpperCase()})
          </div>
        )}
      </div>
    </div>
  );
}

/**
 * ============================================
 * 完整集成示例
 * ============================================
 */

/**
 * 最小化集成示例：只需几行代码就能实现流式聊天
 */
export function MinimalStreamChatExample() {
  const [response, setResponse] = useState('');
  const [isLoading, setIsLoading] = useState(false);

  const handleSendMessage = async () => {
    const message = '你好，请介绍一下你自己';
    setIsLoading(true);
    setResponse('');

    try {
      const response = await fetch('http://localhost:8000/api/chat/1/message', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': 'Bearer YOUR_TOKEN',
        },
        body: JSON.stringify({ content: message }),
      });

      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = '';

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value);
        const lines = buffer.split('\n\n');

        for (let i = 0; i < lines.length - 1; i++) {
          if (lines[i].startsWith('data: ')) {
            try {
              const event = JSON.parse(lines[i].slice(6));
              if (event.type === 'content_chunk') {
                setResponse((prev) => prev + event.content);
              }
            } catch (e) {
              // 忽略解析错误
            }
          }
        }

        buffer = lines[lines.length - 1];
      }
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="minimal-example">
      <h3>最小化示例</h3>
      <button onClick={handleSendMessage} disabled={isLoading}>
        {isLoading ? '正在流式输出...' : '开始流式聊天'}
      </button>
      <div className="response">
        {response || '点击按钮开始流式对话'}
      </div>
    </div>
  );
}

export default StreamChatExample;
