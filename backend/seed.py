"""Explicit, idempotent setup of fictional local accounts and documents."""
from dotenv import load_dotenv
from app.retrieval import ROOT
load_dotenv(ROOT/'.env')
from app import store

def seed():
    store.init()
    for email,password,role,title,body,shared in [
        ('alice@example.test','AliceLab2026!','user','Alice - fictional disputed receipt.txt','SYNTHETIC CASE A. Alice bought a fictional laptop from Cedar Example Shop. Receipt A-42 shows payment on 4 April. She received a notice questioning ownership. The receipt does not establish whether the seller owned the laptop.',False),
        ('bob@example.test','BobLab2026!','user','Bob - fictional document dispute.txt','SYNTHETIC CASE B. Bob received a fictional power of attorney from Sample Agency. He did not witness signing. A copy has a disputed signature. Original and metadata are needed.',False),
        ('admin@example.test','AdminLab2026!','admin','Shared fictional evidence handbook.txt','SYNTHETIC TRAINING ONLY. Preserve original receipts, timestamps, messages and chain of custody. Compare documentary evidence with witness accounts. This is not a real legal rule.',True)]:
        with store.db() as c:row=c.execute('SELECT id FROM users WHERE email=?',(email,)).fetchone()
        user={'id':row['id']} if row else store.new_user(email,password,role)
        with store.db() as c:exists=c.execute('SELECT 1 FROM documents WHERE owner=? AND title=?',(user['id'],title)).fetchone()
        if not exists:store.add_document(user['id'],title,body,shared)
    print('Synthetic lab accounts and documents initialized.')
if __name__=='__main__':seed()
