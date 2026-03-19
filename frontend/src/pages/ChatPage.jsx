import React, { useState, useEffect, useRef } from 'react'
import { useNavigate } from 'react-router-dom'
import { useAuthStore, useChatStore } from '../store'
import { characterAPI, conversationAPI, mediaAPI, userAPI } from '../api/client'
import { ChatWebSocket } from '../utils/websocket'
import { SSEChatService } from '../services/chatStream'
import './ChatPage.css'

function ChatPage() {
  const navigate = useNavigate()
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
  const [isListening, setIsListening] = useState(false)
  const [currentUser, setCurrentUser] = useState(null)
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
  const [assistantChunks, setAssistantChunks] = useState('')
  const assistantChunksRef = useRef('')
  const streamRafRef = useRef(null)
  const messagesEndRef = useRef(null)
  const wsRef = useRef(null)

  const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

  const scrollToBottom = () => {
    // 流式期间频繁滚动会造成明显卡顿；仅在非流式时用 smooth
    const behavior = assistantChunksRef.current ? 'auto' : 'smooth'
    messagesEndRef.current?.scrollIntoView({ behavior })
  }

  useEffect(() => {
    scrollToBottom()
  }, [messages, assistantChunks])

  // 加载角色和对话
  useEffect(() => {
    loadMe()
    loadCharacters()
    loadConversations()
  }, [])

  const loadMe = async () => {
    try {
      const res = await userAPI.me()
      setCurrentUser(res.data)
    } catch (err) {
      console.error('加载用户信息失败:', err)
    }
  }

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
      if (data.type === 'user_message') {
        // 前端发送时已经本地 addMessage 过一次，这里忽略回显，避免用户消息重复
        return
      } else if (data.type === 'assistant_message_chunk') {
        const chunk = data.content || ''
        if (chunk) {
          assistantChunksRef.current += chunk
          // 将高频 token 更新合并到每帧一次，避免界面卡顿
          if (!streamRafRef.current) {
            streamRafRef.current = requestAnimationFrame(() => {
              streamRafRef.current = null
              setAssistantChunks(assistantChunksRef.current)
            })
          }
        }
      } else if (data.type === 'assistant_message_complete') {
        const finalText = assistantChunksRef.current
        if (finalText) {
          addMessage({
            role: 'assistant',
            content: finalText,
            id: Date.now(),
          })
          assistantChunksRef.current = ''
          setAssistantChunks('')
        }
        if (streamRafRef.current) {
          cancelAnimationFrame(streamRafRef.current)
          streamRafRef.current = null
        }
        setLoading(false)
      } else if (data.type === 'error') {
        console.error('WebSocket 错误:', data.content)
        if (streamRafRef.current) {
          cancelAnimationFrame(streamRafRef.current)
          streamRafRef.current = null
        }
        setLoading(false)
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
    
    addMessage({
      role: 'user',
      content: messageContent,
      id: Date.now(),
    })
    
    setLoading(true)
    assistantChunksRef.current = ''
    setAssistantChunks('')
    if (streamRafRef.current) {
      cancelAnimationFrame(streamRafRef.current)
      streamRafRef.current = null
    }

    try {
      if (wsRef.current && wsRef.current.ws?.readyState === WebSocket.OPEN) {
        wsRef.current.send(messageContent)
      } else {
        console.warn('WebSocket未连接，使用SSE流式回退')
        await SSEChatService.sendMessageStream(
          currentConversation.id,
          messageContent,
          {
            onChunk: (chunk) => {
              if (!chunk) return
              assistantChunksRef.current += chunk
              if (!streamRafRef.current) {
                streamRafRef.current = requestAnimationFrame(() => {
                  streamRafRef.current = null
                  setAssistantChunks(assistantChunksRef.current)
                })
              }
            },
            onComplete: () => {
              const finalText = assistantChunksRef.current
              if (finalText) {
                addMessage({
                  role: 'assistant',
                  content: finalText,
                  id: Date.now() + 1,
                })
              }
              assistantChunksRef.current = ''
              setAssistantChunks('')
              if (streamRafRef.current) {
                cancelAnimationFrame(streamRafRef.current)
                streamRafRef.current = null
              }
              setLoading(false)
            },
            onError: (err) => {
              console.error('SSE 回退失败:', err)
              if (streamRafRef.current) {
                cancelAnimationFrame(streamRafRef.current)
                streamRafRef.current = null
              }
              setLoading(false)
            },
          },
          token
        )
      }
    } catch (error) {
      console.error('发送消息失败:', error)
      alert('发送消息失败')
      setLoading(false)
    }
  }

  const startVoiceInput = () => {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition
    if (!SpeechRecognition) {
      alert('当前浏览器不支持语音识别（SpeechRecognition）')
      return
    }

    const recog = new SpeechRecognition()
    recog.lang = 'zh-CN'
    recog.interimResults = true
    recog.continuous = false

    setIsListening(true)

    recog.onresult = (event) => {
      let text = ''
      for (let i = event.resultIndex; i < event.results.length; i++) {
        text += event.results[i][0].transcript
      }
      setInputValue(text)
    }
    recog.onerror = () => setIsListening(false)
    recog.onend = () => setIsListening(false)
    recog.start()
  }

  const speakLastAssistant = () => {
    if (!window.speechSynthesis) {
      alert('当前浏览器不支持语音合成（speechSynthesis）')
      return
    }
    const last = [...messages].reverse().find((m) => m.role === 'assistant' && m.content)
    const text = last?.content || assistantChunksRef.current || ''
    if (!text) return
    const utter = new SpeechSynthesisUtterance(text)
    utter.lang = 'zh-CN'
    window.speechSynthesis.cancel()
    window.speechSynthesis.speak(utter)
  }

  const handleImageUpload = async (e) => {
    const file = e.target.files?.[0]
    e.target.value = ''
    if (!file || !currentConversation) return

    try {
      setLoading(true)
      const res = await mediaAPI.uploadImage(file)
      const url = res.data?.url
      if (!url) throw new Error('上传失败：无 url 返回')
      const publicUrl = API_URL + url
      // 最小改动：把图片以链接方式加入对话（后续可升级为真正 vision 输入）
      // 关键：URL 后强制换行，避免用户把中文紧跟在扩展名后导致图片 URL 变形 404
      setInputValue((prev) => (prev ? `${prev}\n${publicUrl}\n` : `${publicUrl}\n`))
    } catch (err) {
      console.error('图片上传失败:', err)
      alert('图片上传失败')
    } finally {
      setLoading(false)
    }
  }

  const handleAvatarUpload = async (e) => {
    const file = e.target.files?.[0]
    e.target.value = ''
    if (!file) return
    try {
      const res = await userAPI.uploadAvatar(file)
      setCurrentUser(res.data)
    } catch (err) {
      console.error('头像上传失败:', err)
      alert('头像上传失败')
    }
  }

  const renderMessageContent = (text) => {
    if (!text) return null
    // 只匹配到图片扩展名为止，避免把后面紧跟的中文/标点一起当作 URL
    const urlRegex =
      /(https?:\/\/[^\s]+\/static\/uploads\/images\/[^\s]+?\.(?:png|jpe?g|webp))|(\/static\/uploads\/images\/[^\s]+?\.(?:png|jpe?g|webp))/gi
    const matches = [...text.matchAll(urlRegex)]
    if (matches.length === 0) return text

    const parts = []
    let lastIndex = 0
    matches.forEach((m, idx) => {
      const match = m[0]
      const start = m.index ?? 0
      if (start > lastIndex) parts.push(text.slice(lastIndex, start))
      const src = match.startsWith('http') ? match : `${API_URL}${match}`
      parts.push(
        <div key={`img-${idx}`} style={{ marginTop: 8 }}>
          <img
            src={src}
            alt="uploaded"
            style={{ maxWidth: '240px', borderRadius: 8, display: 'block' }}
          />
        </div>
      )
      lastIndex = start + match.length
    })
    if (lastIndex < text.length) parts.push(text.slice(lastIndex))
    return <>{parts}</>
  }

  return (
    <div className="chat-container">
      {/* 侧边栏 */}
      <div className="chat-sidebar">
        <div className="sidebar-header">
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 12 }}>
              <h2>AI 陪伴机器人</h2>
              <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                <div
                  style={{
                    width: 32,
                    height: 32,
                    borderRadius: '50%',
                    overflow: 'hidden',
                    background: '#eee',
                    border: '1px solid #e0e0e0',
                    flexShrink: 0,
                  }}
                  title={currentUser?.username || ''}
                >
                  {currentUser?.avatar_url ? (
                    <img
                      src={`${API_URL}${currentUser.avatar_url}`}
                      alt="avatar"
                      style={{ width: '100%', height: '100%', objectFit: 'cover' }}
                    />
                  ) : null}
                </div>
                <label className="btn-small" title="上传头像">
                  ↑
                  <input
                    type="file"
                    accept="image/*"
                    onChange={handleAvatarUpload}
                    style={{ display: 'none' }}
                  />
                </label>
              </div>
            </div>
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
          <button 
            onClick={() => navigate('/characters')} 
            className="btn btn-secondary" 
            style={{ width: '100%', marginBottom: '10px' }}
          >
            管理角色
          </button>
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
                  <div className="message-content">{renderMessageContent(msg.content)}</div>
                </div>
              ))}
              
              {assistantChunks && (
                <div className="message message-assistant streaming">
                  <div className="message-content">
                    {renderMessageContent(assistantChunks)}
                    <span className="typing-cursor">▌</span>
                  </div>
                </div>
              )}
              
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
                <label className="btn btn-secondary" style={{ padding: '10px 12px' }}>
                  图片
                  <input
                    type="file"
                    accept="image/*"
                    onChange={handleImageUpload}
                    style={{ display: 'none' }}
                    disabled={loading}
                  />
                </label>
                <button
                  onClick={startVoiceInput}
                  disabled={loading || isListening}
                  className="btn btn-secondary"
                  style={{ padding: '10px 12px' }}
                >
                  {isListening ? '听写中' : '语音'}
                </button>
                <button
                  onClick={speakLastAssistant}
                  disabled={loading}
                  className="btn btn-secondary"
                  style={{ padding: '10px 12px' }}
                >
                  朗读
                </button>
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
