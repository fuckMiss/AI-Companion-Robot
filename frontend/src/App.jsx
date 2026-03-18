import React, { useState, useEffect } from 'react'
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { useAuthStore } from './store'
import LoginPage from './pages/LoginPage'
import RegisterPage from './pages/RegisterPage'
import ChatPage from './pages/ChatPage'
import CharacterPage from './pages/CharacterPage'
import './App.css'

function App() {
  const { isLoggedIn } = useAuthStore()
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    // 检查用户是否已登录
    setLoading(false)
  }, [])

  if (loading) {
    return <div className="app-loading">加载中...</div>
  }

  return (
    <BrowserRouter>
      <Routes>
        <Route
          path="/login"
          element={isLoggedIn ? <Navigate to="/chat" /> : <LoginPage />}
        />
        <Route
          path="/register"
          element={isLoggedIn ? <Navigate to="/chat" /> : <RegisterPage />}
        />
        <Route
          path="/chat"
          element={isLoggedIn ? <ChatPage /> : <Navigate to="/login" />}
        />
        <Route
          path="/characters"
          element={isLoggedIn ? <CharacterPage /> : <Navigate to="/login" />}
        />
        <Route path="/" element={<Navigate to="/chat" />} />
      </Routes>
    </BrowserRouter>
  )
}

export default App
