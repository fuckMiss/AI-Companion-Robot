export class ChatWebSocket {
  constructor(conversationId, token) {
    this.conversationId = conversationId
    this.token = token
    this.ws = null
    this.messageHandlers = []
    this.onConnected = null
    this.onDisconnected = null
  }

  connect() {
    return new Promise((resolve, reject) => {
      const wsUrl = import.meta.env.VITE_WS_URL || 'ws://localhost:8000'
      const url = `${wsUrl}/ws/chat/${this.conversationId}?token=${this.token}`

      this.ws = new WebSocket(url)

      this.ws.onopen = () => {
        console.log('WebSocket 已连接')
        if (this.onConnected) this.onConnected()
        resolve()
      }

      this.ws.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data)
          this.messageHandlers.forEach((handler) => handler(data))
        } catch (error) {
          console.error('解析消息失败:', error)
        }
      }

      this.ws.onerror = (error) => {
        console.error('WebSocket 错误:', error)
        reject(error)
      }

      this.ws.onclose = () => {
        console.log('WebSocket 已断开连接')
        if (this.onDisconnected) this.onDisconnected()
      }
    })
  }

  send(content) {
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify({ content }))
    } else {
      console.warn('WebSocket 未连接')
    }
  }

  onMessage(handler) {
    this.messageHandlers.push(handler)
  }

  disconnect() {
    if (this.ws) {
      this.ws.close()
    }
  }
}
