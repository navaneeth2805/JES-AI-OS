"""Tk native chat companion. Start the JES server separately."""
import tkinter as tk
from tkinter import ttk, messagebox
from concurrent.futures import ThreadPoolExecutor
from queue import Queue,Empty
from clients.transport import Client

def main():
    root=tk.Tk();root.title('JES AI · Desktop Companion');root.geometry('880x670');root.minsize(520,480)
    pool=ThreadPoolExecutor(max_workers=1);events=Queue();client=None;current=None;ids=[];busy=False
    top=ttk.Frame(root,padding=10);top.pack(fill='x')
    origin=tk.StringVar(value='http://127.0.0.1:8765');ttk.Label(top,text='JES server').pack(side='left');ttk.Entry(top,textvariable=origin).pack(side='left',fill='x',expand=True,padx=6)
    login=ttk.Frame(root,padding=10);login.pack(fill='x');user=tk.StringVar();password=tk.StringVar();ttk.Label(login,text='Username').pack(side='left');ttk.Entry(login,textvariable=user,width=16).pack(side='left');ttk.Label(login,text='Password').pack(side='left');ttk.Entry(login,textvariable=password,show='*',width=16).pack(side='left')
    bar=ttk.Frame(root,padding=10);bar.pack(fill='x');chats=ttk.Combobox(bar,state='readonly');chats.pack(side='left',fill='x',expand=True);models=ttk.Combobox(bar,state='readonly',width=23);models.pack(side='left',padx=5)
    output=tk.Text(root,wrap='word',state='disabled',padx=12,pady=12);output.pack(fill='both',expand=True,padx=10)
    prompt=tk.Text(root,height=4,wrap='word');prompt.pack(fill='x',padx=10,pady=6);status=tk.StringVar(value='Start JES locally, then connect.');ttk.Label(root,textvariable=status,wraplength=800).pack(fill='x',padx=10)
    buttons=[]
    def text(s,clear=False):
        output.configure(state='normal')
        if clear:output.delete('1.0','end')
        output.insert('end',s);output.see('end');output.configure(state='disabled')
    def submit(fn,done=lambda x:None):
        nonlocal busy
        if busy:return
        busy=True
        for b in buttons:b.configure(state='disabled')
        chats.configure(state='disabled');models.configure(state='disabled')
        def job():
            try:events.put(('done',done,fn()))
            except Exception as e:events.put(('error',None,str(e)))
        pool.submit(job)
    def poll():
        nonlocal busy,current,ids
        try:
            while True:
                kind,cb,val=events.get_nowait()
                if kind=='token':text(val);continue
                busy=False
                for b in buttons:b.configure(state='normal')
                chats.configure(state='readonly');models.configure(state='readonly')
                if kind=='error':
                    status.set(val)
                    if client and client.workspace is None:current=None;ids=[];chats['values']=[];chats.set('');text('',True)
                else:cb(val)
        except Empty:pass
        root.after(50,poll)
    def refresh_data():return client.request('/api/chats'),client.request('/api/health')
    def update(result):
        nonlocal ids
        rows,h=result;ids=[r['id'] for r in rows];chats['values']=[r['title'] for r in rows]
        if current in ids:chats.current(ids.index(current))
        else:chats.set('')
        old=models.get();models['values']=h['models'];models.set(old if old in h['models'] else (h['models'][0] if h['models'] else ''))
        status.set('Connected' if h['connected'] else 'Server connected · Ollama offline')
    def connect(signin=False):
        nonlocal current,ids,client
        if busy:return
        try:
            candidate=Client(origin.get())
        except ValueError as e:status.set(str(e));return
        if client:client.close()
        client=candidate;current=None;ids=[];text('',True);chats.set('');models.set('');prompt.delete('1.0','end')
        u,p=user.get(),password.get();password.set('')
        def job():
            if signin:client.login(u,p)
            else:client.connect()
            return refresh_data()
        submit(job,update)
    def choose(_=None):
        nonlocal current
        i=chats.current()
        if busy or i<0 or i>=len(ids):return
        current=ids[i];cid=current
        def display(c):text(''.join(('You' if m['role']=='user' else 'JES AI')+'\n'+m['content']+'\n\n' for m in c['messages']),True)
        submit(lambda:client.request('/api/chats/'+cid),display)
    chats.bind('<<ComboboxSelected>>',choose)
    def new():
        nonlocal current
        current=None;chats.set('');text('',True)
    def send():
        nonlocal current
        if not client or not models.get():status.set('Connect and select a model first.');return
        content=prompt.get('1.0','end-1c').strip();model=models.get();cid=current
        if not content:return
        if len(content)>24000:status.set('Message is too long.');return
        prompt.delete('1.0','end');text('You\n'+content+'\n\nJES AI\n')
        def job():
            actual=cid or client.request('/api/chats','POST',{})['id'];state='interrupted'
            for e in client.stream(actual,content,model):
                if e['type']=='token':events.put(('token',None,e['text']))
                elif e['type']=='done':state=e['status']
                elif e['type']=='error':events.put(('token',None,'\n'+e['text']))
            return actual,state,refresh_data()
        def finish(result):
            nonlocal current
            current,state,data=result;text('\n\n');update(data);status.set('Response '+state)
        submit(job,finish)
    def logout():
        if not client:return
        def done(_):new();chats['values']=[];models['values']=[];models.set('');prompt.delete('1.0','end');status.set('Signed out')
        submit(client.logout,done)
    def button(parent,label,fn):
        b=ttk.Button(parent,text=label,command=fn);b.pack(side='left',padx=3);buttons.append(b)
    button(top,'Connect',connect);button(login,'Sign in',lambda:connect(True));button(login,'Sign out',logout);button(bar,'New',new);button(bar,'Sync',lambda:submit(refresh_data,update) if client else None);button(bar,'Send',send)
    def close():
        if busy and not messagebox.askyesno('JES','A request is running. Close the window?'):return
        if not busy and client:client.close()
        pool.shutdown(wait=False,cancel_futures=True);root.destroy()
    root.protocol('WM_DELETE_WINDOW',close);root.after(50,poll);root.mainloop()
if __name__=='__main__':main()
