"""Normal live integration smoke, using synthetic case facts, historical legal excerpts and a temporary DB."""
import os, asyncio, tempfile
from pathlib import Path
from dotenv import load_dotenv
from app.retrieval import ROOT, LegalIndex
load_dotenv(ROOT/'.env')
from app import store
from app.agent import run_agent
from seed import seed

async def main():
    if not os.getenv('GEMINI_API_KEY','').strip():raise SystemExit('Set GEMINI_API_KEY in .env first.')
    with tempfile.TemporaryDirectory() as d:
        os.environ['LEXLEB_DB']=str(Path(d)/'smoke.sqlite3')
        seed();user=store.user_for(store.login('alice@example.test','AliceLab2026!'))
        result=await run_agent('In the fictional theft case, search the Lebanese legal corpus and my laptop receipt; compare the evidence and verify the source ID. Cite the relevant sources.',[],LegalIndex(),user['id'],'off')
        print('Provider:',result['provider'],'Model:',result['model'],'Complete:',result['complete'])
        for x in result['trace']:print(x['tool'],x['status'],x['source_ids'])
        print(result['answer'])
        assert result['provider']=='gemini' and result['trace'] and result['citations_used'], 'Live agent did not return a grounded tool-based answer.'
        assert result['complete'], 'Live response was incomplete.'
if __name__=='__main__':asyncio.run(main())
