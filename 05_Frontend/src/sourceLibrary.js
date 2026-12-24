import {api,backendMode} from './api'
import {sourceRecords} from './sourceRecords'
// Load every API page; do not silently truncate the library at fifty records.
export async function loadSourceRecords(){
  if(!backendMode)return sourceRecords
  const items=[]
  for(let page=1;;page++){
    const {data}=await api.get('/sources',{params:{page,page_size:50}})
    if(!Array.isArray(data.items)||!Number.isInteger(data.total))throw new Error('Invalid source response')
    items.push(...data.items)
    if(items.length>=data.total)return items
    if(!data.items.length)throw new Error('Incomplete source response')
  }
}
