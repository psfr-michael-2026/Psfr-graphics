"""Finite, exact-approved TikTok campaign. No other channel is writable."""
import json,sys,hashlib,subprocess,urllib.request
from pathlib import Path
from datetime import datetime,timezone
from psfr import buffer
from approved_topup import request,read_post
ROOT=Path(__file__).resolve().parent
CID='6adac5fe778b240e2f96a871'
BASE=ROOT/'approved/tiktok-transition-20261208'
RECEIPTS=BASE/'receipts.json'
def save(state):
 RECEIPTS.write_text(json.dumps(state,indent=2)+'\n')
 subprocess.run(['git','add',str(RECEIPTS.relative_to(ROOT))],check=True)
 if subprocess.run(['git','diff','--cached','--quiet']).returncode:
  subprocess.run(['git','commit','-m','PSFR: record exact approved TikTok campaign receipt'],check=True)
  subprocess.run(['git','push','origin','HEAD:main'],check=True)
def main():
 print('Campaign now owned by existing Buffer UI posts. API disabled to prevent duplicates; reconcile UI IDs before any future API use.')
 return
 now=datetime.now(timezone.utc)
 if not datetime(2026,12,8,tzinfo=timezone.utc)<=now<datetime(2026,12,16,tzinfo=timezone.utc):
  print('Outside finite campaign window; no calls.');return
 bank=json.loads((BASE/'campaign.json').read_text());assert bank['approved'] and len(bank['items'])==14
 state=json.loads(RECEIPTS.read_text()) if RECEIPTS.exists() else {}
 head=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
 c=buffer('query {channel(input:{id:'+json.dumps(CID)+'}) {id isDisconnected isLocked isQueuePaused}}')['channel']
 assert c['id']==CID and not any(c[k] for k in ['isDisconnected','isLocked','isQueuePaused'])
 for p in bank['items']:
  pid=p['id']; r=state.get(pid)
  if r and (r.get('status') in ['pending','uncertain'] or r.get('schedule_status') in ['pending','uncertain']):raise RuntimeError('Reconcile uncertain receipt '+pid)
  due=datetime.fromisoformat(p['dueAt'].replace('Z','+00:00'))
  if due<=now:continue
  local=BASE/p['video'];assert hashlib.sha256(local.read_bytes()).hexdigest()==p['sha256']
  if not r:
   url='https://raw.githubusercontent.com/psfr-michael-2026/Psfr-graphics/'+head+'/approved/tiktok-transition-20261208/'+p['video']
   with urllib.request.urlopen(url,timeout=60) as res:assert hashlib.sha256(res.read()).hexdigest()==p['sha256']
   r=state[pid]={'status':'pending','url':url,'dueAt':p['dueAt']};save(state)
   try:result=buffer(request(p,CID,'tiktok','automatic',url,draft=True))['createPost']
   except Exception:r['status']='uncertain';save(state);raise
   if not result.get('post',{}).get('id'):r.update(status='rejected',response=result);save(state);raise RuntimeError('Draft rejected')
   r.update(status='accepted',post_id=result['post']['id']);save(state)
  assert r.get('post_id'), 'Unresolved receipt'
  live=read_post(r['post_id']);assert live['channelId']==CID and live['text']==p['caption'] and live['schedulingType']=='automatic'
  assert datetime.fromisoformat(live['dueAt'].replace('Z','+00:00'))==due
  assert any(a.get('source')==r['url'] and a.get('mimeType','').startswith('video/') for a in live['assets'])
  r['last_status']=live;save(state)
 full=False
 for p in bank['items']:
  r=state.get(p['id']);due=datetime.fromisoformat(p['dueAt'].replace('Z','+00:00'))
  if due<=now or not r:continue
  live=read_post(r['post_id'])
  if live['status']=='scheduled':print('VERIFIED',p['id'],p['dueAt'],'scheduled');continue
  assert live['status']=='draft'
  if full:continue
  r['schedule_status']='pending';save(state)
  try:res=buffer(request(p,CID,'tiktok','automatic',r['url'],pid=r['post_id'],draft=False))['editPost']
  except Exception:r['schedule_status']='uncertain';save(state);raise
  if res.get('__typename')=='LimitReachedError':
   r['schedule_status']='capacity_wait';save(state);full=True;print('CAPACITY: retained approved drafts');continue
  if not res.get('post',{}).get('id'):
   r.update(schedule_status='rejected',response=res);save(state);raise RuntimeError('Schedule rejected: '+json.dumps(res))
  live=read_post(r['post_id']);assert live['status']=='scheduled' and live['text']==p['caption'] and live['channelId']==CID
  assert datetime.fromisoformat(live['dueAt'].replace('Z','+00:00'))==due
  r.update(schedule_status='verified',last_status=live);save(state);print('VERIFIED',p['id'],p['dueAt'],'scheduled',flush=True)
 counts={}
 for p in bank['items']:
  r=state.get(p['id'])
  if not r:continue
  live=read_post(r['post_id']);assert live['channelId']==CID and live['text']==p['caption']
  r['last_status']=live;counts[live['status']]=counts.get(live['status'],0)+1
 save(state);print('FINAL_CAMPAIGN_COUNTS',json.dumps(counts),flush=True)
if __name__=='__main__':main()
