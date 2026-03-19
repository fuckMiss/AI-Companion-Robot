import axios from 'axios'

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

const api = axios.create({
  baseURL: API_BASE_URL,
})

// 请求拦截器 - 添加 JWT 令牌
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('access_token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

// 响应拦截器 - 处理认证错误
api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem('access_token')
      localStorage.removeItem('refresh_token')
      window.location.href = '/login'
    }
    return Promise.reject(error)
  }
)

// 认证相关 API
export const authAPI = {
  register: (username, email, password) =>
    api.post('/api/auth/register', { username, email, password }),
  login: (username, password) =>
    api.post('/api/auth/login', { username, password }),
  refresh: (refreshToken) =>
    api.post('/api/auth/refresh', { token: refreshToken }),
}

// 角色相关 API
export const characterAPI = {
  list: () => api.get('/api/characters/'),
  get: (id) => api.get(`/api/characters/${id}`),
  create: (data) => api.post('/api/characters/', data),
  update: (id, data) => api.put(`/api/characters/${id}`, data),
  delete: (id) => api.delete(`/api/characters/${id}`),
}

// 对话相关 API
export const conversationAPI = {
  list: () => api.get('/api/conversations/'),
  get: (id) => api.get(`/api/conversations/${id}`),
  create: (data) => api.post('/api/conversations/', data),
  delete: (id) => api.delete(`/api/conversations/${id}`),
}

// 聊天相关 API
export const chatAPI = {
  sendMessage: (conversationId, content) =>
    api.post(`/api/chat/${conversationId}/message`, { content }),
}

// 用户相关 API
export const userAPI = {
  me: () => api.get('/api/users/me'),
  uploadAvatar: (file) => {
    const form = new FormData()
    form.append('file', file)
    return api.post('/api/users/me/avatar', form, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
  },
}

// 多模态（图片上传预留）
export const mediaAPI = {
  uploadImage: (file) => {
    const form = new FormData()
    form.append('file', file)
    return api.post('/api/media/images', form, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
  },
}

export default api
