import axios from 'axios'
export const backendMode=import.meta.env.VITE_USE_BACKEND==='true'
export const api=axios.create({baseURL:import.meta.env.VITE_API_BASE_URL || '/api',timeout:70000})
const sessionKey='yuanhang.session'
let sessionToken=''
if(backendMode){
  try{sessionToken=sessionStorage.getItem(sessionKey)||''}catch{/* Storage disabled: memory only. */}
}
export function hasSession(){return !!sessionToken}
export function setToken(token){
  sessionToken=token
  try{
    if(token)sessionStorage.setItem(sessionKey,token)
    else sessionStorage.removeItem(sessionKey)
  }catch{/* Storage disabled: memory only. */}
}
api.interceptors.request.use(config=>{
  if(sessionToken && config.url!=='/auth/login' && !config.headers.Authorization)
    config.headers.Authorization=`Bearer ${sessionToken}`
  return config
},undefined,{synchronous:true})
api.interceptors.response.use(undefined,error=>{
  // Ignore late responses from a previous account.
  if(error.response?.status===401 && sessionToken &&
     error.config?.headers?.Authorization===`Bearer ${sessionToken}`){
    setToken('')
    window.dispatchEvent(new Event('yuanhang:expired'))
  }
  return Promise.reject(error)
})
export const screenCompliance=(payload,directory=false)=>api.post('/compliance/screen',payload,{params:directory?{directory:true}:{}})
export const askQuestion=(payload,options={})=>api.post('/qa',payload,{timeout:135000,...options})

export function endSession(){
  const oldToken=sessionToken
  setToken('')
  if(oldToken)return api.post('/auth/logout',null,{headers:{Authorization:`Bearer ${oldToken}`}})
  return Promise.resolve()
}
