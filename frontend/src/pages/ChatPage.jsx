import React, { useState, useEffect, useRef } from 'react'
import { useAuthStore, useChatStore } from '../store'
import { characterAPI, conversationAPI, chatAPI } from '../api/client'
import { ChatWebSocket } from '../utils/websocket'
import './ChatPage.css'

function ChatPage() {
  const { logout } = useAuthStore()
  const token = useAuthStore((state) => state.token)
  const {
    conversations,
    setConversations,
    currentConversation,
    setCurrentConversation,
    messages,
    setMessages,
    addMessage,
    characters,
    setCharacters,
    currentCharacter,
    setCurrentCharacter,
  } = useChatStore()

  const [inputValue, setInputValue] = useState('')
  const [loading, setLoading] = useState(false)
  const [showCharacterModal, setShowCharacterModal] = useState(false)
  const [characterForm, setCharacterForm] = useState({
    name: '',
    description: '',
    personality: '',
    voice: 'default',
    system_prompt: '',
  })
  const [showNewConversation, setShowNewConversation] = useState(false)
  const [newConversationTitle, setNewConversationTitle] = useState('')
  const messagesEndRef = useRef(null)
  const wsRef = useRef(null)

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }

  useEffect(() => {
    scrollToBottom()
  }, [messages])

  // 加载角色和对话
  useEffect(() => {
    loadCharacters()
    loadConversations()
  }, [])

  const loadCharacters = async () => {
    try {
      const response = await characterAPI.list()
      setCharacters(response.data)
      if (response.data.length > 0 && !currentCharacter) {
        setCurrentCharacter(response.data[0])
      }
    } catch (error) {
      console.error('加载角色失败:', error)
    }
  }

  const loadConversations = async () => {
    try {
      const response = await conversationAPI.list()
      setConversations(response.data)
      if (response.data.length > 0 && !currentConversation) {
        selectConversation(response.data[0])
      }
    } catch (error) {
      console.error('加载对话失败:', error)
    }
  }

  const selectConversation = async (conversation) => {
    setCurrentConversation(conversation)
    try {
      const response = await conversationAPI.get(conversation.id)
      setMessages(response.data.messages || [])
      connectWebSocket(conversation.id)
    } catch (error) {
      console.error('加载对话失败:', error)
    }
  }

  const connectWebSocket = (conversationId) => {
    if (wsRef.current) {
      wsRef.current.disconnect()
    }

    wsRef.current = new ChatWebSocket(conversationId, token)

    wsRef.current.onMessage((data) => {
      if (data.type === 'user_message' || data.type === 'assistant_message_chunk') {
        addMessage({
          role: data.role,
          content: data.content || '',
          id: Date.now(),
        })
      }
    })

    wsRef.current.connect()
      .then(() => console.log('WebSocket 已连接'))
      .catch((err) => console.error('WebSocket 连接失败:', err))
  }

  const createCharacter = async (e) => {
    e.preventDefault()
    try {
      await characterAPI.create(characterForm)
      setCharacterForm({
        name: '',
        description: '',
        personality: '',
        voice: 'default',
        system_prompt: '',
      })
      setShowCharacterModal(false)
      loadCharacters()
    } catch (error) {
      console.error('创建角色失败:', error)
    }
  }

  const createNewConversation = async () => {
    if (!newConversationTitle.trim() || !currentCharacter) return

    try {
      const response = await conversationAPI.create({
        title: newConversationTitle,
        character_id: currentCharacter.id,
      })
      setNewConversationTitle('')
      setShowNewConversation(false)
      loadConversations()
      selectConversation(response.data)
    } catch (error) {
      console.error('创建对话失败:', error)
    }
  }

  const handleSendMessage = async () => {
    if (!inputValue.trim() || !currentConversation) return

    const messageContent = inputValue
    setInputValue('')
    setLoading(true)

    try {
      if (wsRef.current && wsRef.current.ws?.readyState === WebSocket.OPEN) {
        wsRef.current.send(messageContent)
      } else {
        // 回退到 HTTP API
        const response = await chatAPI.sendMessage(currentConversation.id, messageContent)
        addMessage({
          role: 'user',
          content: messageContent,
          id: Date.now(),
        })
        addMessage({
          role: 'assistant',
          content: response.data.message,
          id: Date.now() + 1,
        })
      }
    } catch (error) {
      console.error('发送消息失败:', error)
      alert('发送消息失败')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="chat-container">
      {/* 侧边栏 */}
      <div className="chat-sidebar">
        <div className="sidebar-header">
          <h2>AI 陪伴机器人</h2>
        </div>

        {/* 角色选择 */}
        <div className="sidebar-section">
          <div className="section-header">
            <h3>角色选择</h3>
            <button onClick={() => setShowCharacterModal(true)} className="btn-small">
              +
            </button>
          </div>
          <div className="character-list">
            {characters.map((char) => (
              <div
                key={char.id}
                className={`character-item ${
                  currentCharacter?.id === char.id ? 'active' : ''
                }`}
                onClick={() => setCurrentCharacter(char)}
              >
                <div className="character-name">{char.name}</div>
                <div className="character-desc">{char.description.substring(0, 30)}</div>
              </div>
            ))}
          </div>
        </div>

        {/* 对话列表 */}
        <div className="sidebar-section">
          <div className="section-header">
            <h3>对话</h3>
            <button
              onClick={() => setShowNewConversation(true)}
              className="btn-small"
            >
              +
            </button>
          </div>
          <div className="conversation-list">
            {conversations.map((conv) => (
              <div
                key={conv.id}
                className={`conversation-item ${
                  currentConversation?.id === conv.id ? 'active' : ''
                }`}
                onClick={() => selectConversation(conv)}
              >
                <div className="conversation-title">{conv.title}</div>
                <div className="conversation-date">
                  {new Date(conv.created_at).toLocaleDateString()}
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* 退出按钮 */}
        <div className="sidebar-footer">
          <button onClick={logout} className="btn btn-secondary" style={{ width: '100%' }}>
            退出登录
          </button>
        </div>
      </div>

      {/* 主对话区域 */}
      <div className="chat-main">
        {currentConversation ? (
          <>
            <div className="chat-header">
              <h1>{currentConversation.title}</h1>
              <p>{currentCharacter?.name}</p>
            </div>

            <div className="chat-messages">
              {messages.map((msg, index) => (
                <div key={index} className={`message message-${msg.role}`}>
                  <div className="message-content">{msg.content}</div>
                </div>
              ))}
              <div ref={messagesEndRef} />
            </div>

            <div className="chat-input-area">
              <div className="input-container">
                <input
                  type="text"
                  value={inputValue}
                  onChange={(e) => setInputValue(e.target.value)}
                  onKeyPress={(e) => {
                    if (e.key === 'Enter' && !e.shiftKey) {
                      e.preventDefault()
                      handleSendMessage()
                    }
                  }}
                  placeholder="输入消息... (Shift+Enter 换行, Enter 发送)"
                  disabled={loading}
                />
                <button
                  onClick={handleSendMessage}
                  disabled={loading || !inputValue.trim()}
                  className="btn btn-primary"
                >
                  {loading ? '...' : '发送'}
                </button>
              </div>
            </div>
          </>
        ) : (
          <div className="no-conversation">
            <p>选择或创建一个对话来开始聊天</p>
          </div>
        )}
      </div>

      {/* 创建角色弹窗 */}
      {showCharacterModal && (
        <div className="modal">
          <div className="modal-content">
            <div className="modal-header">
              <h2>创建新角色</h2>
              <button
                className="close-btn"
                onClick={() => setShowCharacterModal(false)}
              >
                ×
              </button>
            </div>
            <form onSubmit={createCharacter}>
              <div className="form-group">
                <label>角色名称</label>
                <input
                  type="text"
                  value={characterForm.name}
                  onChange={(e) =>
                    setCharacterForm({ ...characterForm, name: e.target.value })
                  }
                  required
                />
              </div>
              <div className="form-group">
                <label>角色描述</label>
                <textarea
                  value={characterForm.description}
                  onChange={(e) =>
                    setCharacterForm({
                      ...characterForm,
                      description: e.target.value,
                    })
                  }
                  rows="3"
                  required
                />
              </div>
              <div className="form-group">
                <label>性格设定</label>
                <textarea
                  value={characterForm.personality}
                  onChange={(e) =>
                    setCharacterForm({
                      ...characterForm,
                      personality: e.target.value,
                    })
                  }
                  rows="3"
                  required
                />
              </div>
              <div className="form-group">
                <label>系统提示词</label>
                <textarea
                  value={characterForm.system_prompt}
                  onChange={(e) =>
                    setCharacterForm({
                      ...characterForm,
                      system_prompt: e.target.value,
                    })
                  }
                  rows="4"
                  required
                />
              </div>
              <div className="form-group">
                <label>声音</label>
                <input
                  type="text"
                  value={characterForm.voice}
                  onChange={(e) =>
                    setCharacterForm({ ...characterForm, voice: e.target.value })
                  }
                />
              </div>
              <button type="submit" className="btn btn-primary" style={{ width: '100%' }}>
                创建
              </button>
            </form>
          </div>
        </div>
      )}

      {/* 新建对话弹窗 */}
      {showNewConversation && (
        <div className="modal">
          <div className="modal-content">
            <div className="modal-header">
              <h2>新建对话</h2>
              <button
                className="close-btn"
                onClick={() => setShowNewConversation(false)}
              >
                ×
              </button>
            </div>
            <div className="form-group">
              <label>对话标题</label>
              <input
                type="text"
                value={newConversationTitle}
                onChange={(e) => setNewConversationTitle(e.target.value)}
                placeholder="输入对话标题"
              />
            </div>
            <button
              onClick={createNewConversation}
              className="btn btn-primary"
              style={{ width: '100%' }}
            >
              创建
            </button>
          </div>
        </div>
      )}
    </div>
  )
}

export default ChatPage
