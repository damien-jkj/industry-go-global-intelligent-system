import axios from 'axios'
export const backendMode=import.meta.env.VITE_USE_BACKEND==='true'
export const api=axios.create({baseURL:import.meta.env.VITE_API_BASE_URL || '/api',timeout:70000})
let sessionToken=''
export function setToken(token){sessionToken=token}
api.interceptors.request.use(config=>{if(sessionToken&&!config.headers.Authorization)config.headers.Authorization=`Bearer ${sessionToken}`;return config})
export const screenCompliance=payload=>api.post('/compliance/screen',payload)
export const askQuestion=(payload,options={})=>api.post('/qa',payload,{timeout:135000,...options})

export function endSession(){
  const oldToken=sessionToken
  setToken('')
  if(oldToken)return api.post('/auth/logout',null,{headers:{Authorization:`Bearer ${oldToken}`}})
  return Promise.resolve()
}
