#!/usr/bin/env python3
"""
Web UI for Grooming MVP: submit backlog -> async job -> poll -> show Markdown report.
Run: uvicorn app_web:app --reload --host 0.0.0.0
"""
import os
import tempfile
import threading
import uuid
from pathlib import Path

# Project root for imports
_ROOT = Path(__file__).resolve().parent
import sys
sys.path.insert(0, str(_ROOT))

from dotenv import load_dotenv
load_dotenv(_ROOT / ".env")

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

# Import after path is set
from main import run_grooming_round
from src.tasks import get_stream_step_labels

app = FastAPI(title="Grooming Web", description="AI Backlog Grooming (PO/Tech/QA/User)")

# In-memory job store: job_id -> { status, report?, error? }
_jobs: dict[str, dict] = {}
_lock = threading.Lock()


class GroomingRequest(BaseModel):
    backlog: str = Field(..., min_length=1, description="Epic or User Stories text")
    platform: str = Field(default="", description="平台，如 Web、iOS、API")
    audience: str = Field(default="", description="需求面向对象")
    num_rounds: int = Field(default=1, ge=1, le=5, description="讨论轮数")
    parallel: bool = Field(default=False, description="首轮是否并行四角色")


def _run_job(job_id: str, req: GroomingRequest) -> None:
    try:
        num_rounds = max(1, req.num_rounds)
        stream_step_labels = get_stream_step_labels(num_rounds)
        with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False, encoding="utf-8") as f:
            out_path = Path(f.name)
        try:
            report = run_grooming_round(
                req.backlog,
                out_path,
                platform_text=req.platform or "",
                audience_text=req.audience or "",
                prd_path=os.getenv("GROOMING_PRD_PATH"),
                competitor_dir=os.getenv("GROOMING_COMPETITOR_DIR"),
                pain_points_dir=os.getenv("GROOMING_PAIN_POINTS_DIR"),
                stream_step_labels=stream_step_labels,
                verbose_stream=False,
                num_rounds=num_rounds,
                parallel=req.parallel,
            )
            with _lock:
                _jobs[job_id]["status"] = "completed"
                _jobs[job_id]["report"] = report
        finally:
            if out_path.exists():
                out_path.unlink(missing_ok=True)
    except Exception as e:
        with _lock:
            _jobs[job_id]["status"] = "failed"
            _jobs[job_id]["error"] = str(e)


@app.post("/api/grooming")
def submit_grooming(req: GroomingRequest) -> dict:
    job_id = str(uuid.uuid4())
    with _lock:
        _jobs[job_id] = {"status": "running", "report": None, "error": None}
    t = threading.Thread(target=_run_job, args=(job_id, req))
    t.daemon = True
    t.start()
    return {"job_id": job_id}


@app.get("/api/jobs/{job_id}")
def get_job(job_id: str) -> dict:
    with _lock:
        if job_id not in _jobs:
            raise HTTPException(status_code=404, detail="Job not found")
        j = _jobs[job_id].copy()
    return j


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return _HTML_PAGE


_HTML_PAGE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Grooming 聊天室</title>
  <script src="https://cdn.jsdelivr.net/npm/marked/marked.min.js"></script>
  <style>
    * { box-sizing: border-box; }
    body { font-family: system-ui, sans-serif; max-width: 900px; margin: 0 auto; padding: 1rem; }
    h1 { font-size: 1.25rem; }
    label { display: block; margin-top: 0.75rem; font-weight: 600; }
    textarea { width: 100%; min-height: 120px; padding: 0.5rem; }
    input[type="text"], select { width: 100%; padding: 0.5rem; }
    .row { display: flex; gap: 1rem; }
    .row > * { flex: 1; }
    button { margin-top: 1rem; padding: 0.5rem 1rem; cursor: pointer; }
    #status { margin-top: 1rem; color: #666; }
    #report { margin-top: 1rem; border: 1px solid #ddd; padding: 1rem; border-radius: 6px; background: #fafafa; }
    #report h2, #report h3 { margin-top: 1em; }
    #report pre { overflow-x: auto; }
    .err { color: #c00; }
  </style>
</head>
<body>
  <h1>Grooming 聊天室</h1>
  <p>输入 Backlog（Epic 或 User Stories），由 PO / 技术 / QA / 用户代言人 协作产出精炼报告。</p>
  <form id="f">
    <label>Backlog *</label>
    <textarea name="backlog" required placeholder="As a user I want to...&#10;或粘贴多条需求"></textarea>
    <div class="row">
      <div>
        <label>平台</label>
        <input type="text" name="platform" placeholder="Web / iOS / API / 后台" />
      </div>
      <div>
        <label>面向对象</label>
        <input type="text" name="audience" placeholder="普通用户 / 企业管理员" />
      </div>
    </div>
    <div class="row">
      <div>
        <label>讨论轮数</label>
        <select name="num_rounds">
          <option value="1">1 轮</option>
          <option value="2">2 轮</option>
          <option value="3">3 轮</option>
        </select>
      </div>
      <div style="display:flex;align-items:flex-end;">
        <label><input type="checkbox" name="parallel" /> 首轮并行（四角色同时）</label>
      </div>
    </div>
    <button type="submit" id="btn">开始 Grooming</button>
  </form>
  <div id="status"></div>
  <div id="report"></div>
  <script>
    const form = document.getElementById('f');
    const status = document.getElementById('status');
    const report = document.getElementById('report');
    const btn = document.getElementById('btn');

    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      btn.disabled = true;
      status.textContent = '提交中…';
      report.innerHTML = '';
      const fd = new FormData(form);
      const body = {
        backlog: fd.get('backlog').trim(),
        platform: (fd.get('platform') || '').trim(),
        audience: (fd.get('audience') || '').trim(),
        num_rounds: parseInt(fd.get('num_rounds') || '1', 10),
        parallel: fd.get('parallel') === 'on'
      };
      const res = await fetch('/api/grooming', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body)
      });
      const data = await res.json();
      if (!res.ok) { status.innerHTML = '<span class="err">提交失败</span>'; btn.disabled = false; return; }
      const jobId = data.job_id;
      status.textContent = 'Grooming 执行中，请稍候…';

      const poll = async () => {
        const r = await fetch('/api/jobs/' + jobId);
        const j = await r.json();
        if (j.status === 'completed') {
          status.textContent = '完成。';
          report.innerHTML = marked.parse(j.report || '');
          btn.disabled = false;
          return;
        }
        if (j.status === 'failed') {
          status.innerHTML = '<span class="err">失败: ' + (j.error || '') + '</span>';
          btn.disabled = false;
          return;
        }
        setTimeout(poll, 2000);
      };
      poll();
    });
  </script>
</body>
</html>
"""


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
