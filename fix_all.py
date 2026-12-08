import os

base = r"C:\Users\mustafaa\Desktop\صرمه"

# 1. Fix Dashboard.tsx - change /papers/new to /papers
dash_path = os.path.join(base, "academic_frontend", "src", "pages", "Dashboard.tsx")
with open(dash_path, "r", encoding="utf-8") as f:
    content = f.read()
new_content = content.replace("navigate('/papers/new')", "navigate('/papers')")
if new_content != content:
    with open(dash_path, "w", encoding="utf-8") as f:
        f.write(new_content)
    print("Dashboard.tsx: fixed /papers/new -> /papers")
else:
    print("Dashboard.tsx: no change needed (already fixed or not found)")

# 2. Add /papers route in App.tsx for ExamPapersList
app_path = os.path.join(base, "academic_frontend", "src", "App.tsx")
with open(app_path, "r", encoding="utf-8") as f:
    content = f.read()

# Check if ExamPapersList is already imported
if "ExamPapersList" not in content:
    # Add import
    old_import = "import { PaperDetail } from './pages/PaperDetail';"
    new_import = "import { PaperDetail } from './pages/PaperDetail';\nimport { ExamPapersList } from './pages/ExamPapersList';"
    content = content.replace(old_import, new_import)
    print("App.tsx: added ExamPapersList import")

# Check if /papers route exists
if "/papers\"" not in content and "/papers'" not in content:
    # Add route after /papers/:id route
    old_route = """      <Route
        path="/papers/:id"
        element={<ProtectedRoute><PaperDetail /></ProtectedRoute>}
      />"""
    new_route = """      <Route
        path="/papers/:id"
        element={<ProtectedRoute><PaperDetail /></ProtectedRoute>}
      />
      <Route
        path="/papers"
        element={<ProtectedRoute><ExamPapersList /></ProtectedRoute>}
      />"""
    content = content.replace(old_route, new_route)
    print("App.tsx: added /papers route")
else:
    print("App.tsx: /papers route already exists")

with open(app_path, "w", encoding="utf-8") as f:
    f.write(content)
print("App.tsx: saved")

# 3. Add server-side auth ownership check for update/delete in exam_papers.py
ep_path = os.path.join(base, "academic_backend", "app", "api", "routers", "exam_papers.py")
with open(ep_path, "r", encoding="utf-8") as f:
    content = f.read()

# Check if ownership check is already in update endpoint
if "current_user.id != paper.owner_id" not in content:
    # Add ownership check to update endpoint
    old_update = """@router.patch("/{paper_id}", response_model=ExamPaperResponse)
async def update_exam_paper(
    paper_id: int,
    data: ExamPaperUpdate,
    db: Session = Depends(get_db)
):
    """Update exam paper metadata"""
    service = ExamPaperService(db)
    paper = service.update_paper(paper_id, data)
    
    if not paper:
        raise HTTPException(status_code=404, detail="Exam paper not found")
    
    return ExamPaperResponse.model_validate(paper)"""
    
    new_update = """@router.patch("/{paper_id}", response_model=ExamPaperResponse)
async def update_exam_paper(
    paper_id: int,
    data: ExamPaperUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update exam paper metadata"""
    service = ExamPaperService(db)
    paper = service.get_paper(paper_id)
    if not paper:
        raise HTTPException(status_code=404, detail="Exam paper not found")
    if paper.owner_id is not None and paper.owner_id != current_user.id and current_user.role not in ("admin", "teacher"):
        raise HTTPException(status_code=403, detail="Not authorized to update this paper")
    updated = service.update_paper(paper_id, data)
    return ExamPaperResponse.model_validate(updated)"""
    
    content = content.replace(old_update, new_update)
    print("exam_papers.py: added ownership check to update endpoint")

# Check if ownership check is already in delete endpoint
if "current_user.id != paper.owner_id" not in content or "delete_paper" not in content.split("ownership check")[1] if "ownership check" in content else True:
    # Add ownership check to delete endpoint
    old_delete = """@router.delete("/{paper_id}")
async def delete_exam_paper(paper_id: int, db: Session = Depends(get_db)):
    """Delete exam paper"""
    service = ExamPaperService(db)
    success = service.delete_paper(paper_id)
    
    if not success:
        raise HTTPException(status_code=404, detail="Exam paper not found")
    
    return {"message": "Exam paper deleted successfully"}"""
    
    new_delete = """@router.delete("/{paper_id}")
async def delete_exam_paper(
    paper_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Delete exam paper"""
    service = ExamPaperService(db)
    paper = service.get_paper(paper_id)
    if not paper:
        raise HTTPException(status_code=404, detail="Exam paper not found")
    if paper.owner_id is not None and paper.owner_id != current_user.id and current_user.role not in ("admin", "teacher"):
        raise HTTPException(status_code=403, detail="Not authorized to delete this paper")
    success = service.delete_paper(paper_id)
    
    if not success:
        raise HTTPException(status_code=404, detail="Exam paper not found")
    
    return {"message": "Exam paper deleted successfully"}"""
    
    content = content.replace(old_delete, new_delete)
    print("exam_papers.py: added ownership check to delete endpoint")

with open(ep_path, "w", encoding="utf-8") as f:
    f.write(content)
print("exam_papers.py: saved")

print("\nAll fixes applied!")