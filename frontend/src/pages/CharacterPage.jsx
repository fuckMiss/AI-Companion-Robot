import React, { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { useAuthStore, useChatStore } from '../store'
import { characterAPI } from '../api/client'
import './CharacterPage.css'

function CharacterPage() {
  const navigate = useNavigate()
  const { logout } = useAuthStore()
  const { characters, setCharacters } = useChatStore()
  const [showForm, setShowForm] = useState(false)
  const [editingId, setEditingId] = useState(null)
  const [formData, setFormData] = useState({
    name: '',
    description: '',
    personality: '',
    voice: 'default',
    avatar: '',
    system_prompt: '',
  })
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    loadCharacters()
  }, [])

  const loadCharacters = async () => {
    try {
      const response = await characterAPI.list()
      setCharacters(response.data)
    } catch (error) {
      console.error('加载角色失败:', error)
    }
  }

  const handleInputChange = (e) => {
    const { name, value } = e.target
    setFormData((prev) => ({ ...prev, [name]: value }))
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    setLoading(true)

    try {
      if (editingId) {
        await characterAPI.update(editingId, formData)
      } else {
        await characterAPI.create(formData)
      }
      loadCharacters()
      resetForm()
      setShowForm(false)
    } catch (error) {
      console.error('保存角色失败:', error)
    } finally {
      setLoading(false)
    }
  }

  const handleEdit = (character) => {
    setFormData(character)
    setEditingId(character.id)
    setShowForm(true)
  }

  const handleDelete = async (id) => {
    if (window.confirm('确定要删除这个角色吗？')) {
      try {
        await characterAPI.delete(id)
        loadCharacters()
      } catch (error) {
        console.error('删除角色失败:', error)
      }
    }
  }

  const resetForm = () => {
    setFormData({
      name: '',
      description: '',
      personality: '',
      voice: 'default',
      avatar: '',
      system_prompt: '',
    })
    setEditingId(null)
    setShowForm(false)
  }

  return (
    <div className="character-page">
      <div className="page-header">
        <h1>角色管理</h1>
        <div className="header-actions">
          <button onClick={() => navigate('/chat')} className="btn btn-secondary">
            返回聊天
          </button>
          <button onClick={logout} className="btn btn-secondary">
            退出登录
          </button>
        </div>
      </div>

      <div className="page-content">
        <button
          onClick={() => setShowForm(true)}
          className="btn btn-primary"
          style={{ marginBottom: '24px' }}
        >
          创建新角色
        </button>

        <div className="characters-grid">
          {characters.map((character) => (
            <div key={character.id} className="character-card">
              {character.avatar && (
                <div className="character-avatar">
                  <img src={character.avatar} alt={character.name} />
                </div>
              )}
              <div className="character-info">
                <h3>{character.name}</h3>
                <p className="description">{character.description}</p>
                <p className="personality">
                  <strong>性格:</strong> {character.personality.substring(0, 50)}...
                </p>
                <p className="voice">
                  <strong>声音:</strong> {character.voice}
                </p>
              </div>
              <div className="character-actions">
                <button
                  onClick={() => handleEdit(character)}
                  className="btn btn-secondary"
                >
                  编辑
                </button>
                <button
                  onClick={() => handleDelete(character.id)}
                  className="btn btn-secondary"
                  style={{ background: '#f0f0f0', color: '#d32f2f' }}
                >
                  删除
                </button>
              </div>
            </div>
          ))}
        </div>
      </div>

      {showForm && (
        <div className="modal">
          <div className="modal-content">
            <div className="modal-header">
              <h2>{editingId ? '编辑角色' : '创建新角色'}</h2>
              <button className="close-btn" onClick={resetForm}>
                ×
              </button>
            </div>
            <form onSubmit={handleSubmit}>
              <div className="form-group">
                <label>角色名称</label>
                <input
                  type="text"
                  name="name"
                  value={formData.name}
                  onChange={handleInputChange}
                  required
                />
              </div>
              <div className="form-group">
                <label>角色描述</label>
                <textarea
                  name="description"
                  value={formData.description}
                  onChange={handleInputChange}
                  rows="3"
                  required
                />
              </div>
              <div className="form-group">
                <label>性格设定</label>
                <textarea
                  name="personality"
                  value={formData.personality}
                  onChange={handleInputChange}
                  rows="3"
                  required
                />
              </div>
              <div className="form-group">
                <label>系统提示词</label>
                <textarea
                  name="system_prompt"
                  value={formData.system_prompt}
                  onChange={handleInputChange}
                  rows="4"
                  required
                />
              </div>
              <div className="form-group">
                <label>声音</label>
                <input
                  type="text"
                  name="voice"
                  value={formData.voice}
                  onChange={handleInputChange}
                />
              </div>
              <div className="form-group">
                <label>头像 URL</label>
                <input
                  type="text"
                  name="avatar"
                  value={formData.avatar}
                  onChange={handleInputChange}
                />
              </div>
              <div className="form-actions">
                <button
                  type="button"
                  onClick={resetForm}
                  className="btn btn-secondary"
                >
                  取消
                </button>
                <button type="submit" className="btn btn-primary" disabled={loading}>
                  {loading ? '保存中...' : '保存'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}

export default CharacterPage
