// 统一封装后端调用：注入令牌、中文错误提示、401 自动登出
const TOKEN_KEY = 'studycard_token'
let unauthorizedHandler = null

export function getToken() {
  return localStorage.getItem(TOKEN_KEY) || ''
}

export function setToken(token) {
  if (token) localStorage.setItem(TOKEN_KEY, token)
  else localStorage.removeItem(TOKEN_KEY)
}

export function onUnauthorized(handler) {
  unauthorizedHandler = handler
}

async function request(method, path, body) {
  const headers = {}
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  const token = getToken()
  if (token) headers.Authorization = `Bearer ${token}`

  let resp
  try {
    resp = await fetch(path, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body)
    })
  } catch (err) {
    throw new Error('网络异常：请确认后端已启动（python run.py，端口 8000）')
  }

  if (resp.status === 401) {
    setToken('')
    if (unauthorizedHandler) unauthorizedHandler()
    throw new Error('未登录或登录已过期，请重新登录')
  }

  const contentType = resp.headers.get('content-type') || ''
  if (!resp.ok) {
    let message = `请求失败（HTTP ${resp.status}）`
    if (contentType.includes('application/json')) {
      const data = await resp.json()
      if (data && data.detail) {
        message = typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail)
      }
    }
    throw new Error(message)
  }

  if (contentType.includes('application/json')) return resp.json()
  return resp.text()
}

export const api = {
  get: (path) => request('GET', path),
  post: (path, body) => request('POST', path, body),
  patch: (path, body) => request('PATCH', path, body),
  del: (path) => request('DELETE', path),
  // 导出 CSV：带令牌取文本，再由浏览器触发下载
  async downloadCsv(path, filename) {
    const resp = await fetch(path, {
      headers: { Authorization: `Bearer ${getToken()}` }
    })
    if (!resp.ok) throw new Error(`导出失败（HTTP ${resp.status}）`)
    const text = await resp.text()
    const blob = new Blob([text], { type: 'text/csv;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = filename || 'cards.csv'
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    URL.revokeObjectURL(url)
  }
}
