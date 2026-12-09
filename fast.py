import os
from typing import Optional
import certifi
import pymysql
from pymysql.cursors import DictCursor
from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

# ==========================================
# 1. Pydantic Schemas
# ==========================================
class EmployeeBase(BaseModel):
    name: str = Field(..., min_length=1)
    department: str = Field(..., min_length=1)
    role: str = Field(..., min_length=1)
    salary: float = Field(..., gt=0)

class EmployeeCreate(EmployeeBase):
    emp_id: str = Field(..., min_length=1)

class EmployeeUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1)
    department: Optional[str] = Field(None, min_length=1)
    role: Optional[str] = Field(None, min_length=1)
    salary: Optional[float] = Field(None, gt=0)

class EmployeeResponse(EmployeeBase):
    emp_id: str

# ==========================================
# 2. Domain Model & TiDB Repository
# ==========================================
class Employee:
    def __init__(self, emp_id: str, name: str, department: str, role: str, salary: float):
        self.emp_id = emp_id
        self.name = name
        self.department = department
        self.role = role
        self.salary = float(salary)

    def to_dict(self) -> dict:
        return {
            "emp_id": self.emp_id,
            "name": self.name,
            "department": self.department,
            "role": self.role,
            "salary": self.salary,
        }

class EmployeeManager:
    def __init__(self):
        self.db_config = {
            "host": os.environ["TIDB_HOST"],
            "port": int(os.environ.get("TIDB_PORT", 4000)),
            "user": os.environ["TIDB_USER"],
            "password": os.environ["TIDB_PASSWORD"],
            "database": os.environ.get("TIDB_DB", "test"),
            "cursorclass": DictCursor,
            "ssl_verify_cert": True,
            "ssl_verify_identity": True,
            "ssl_ca": certifi.where(),
            "autocommit": True,
        }
        self._init_db()

    def _connect(self):
        return pymysql.connect(**self.db_config)

    def _init_db(self):
        conn = self._connect()
        try:
            with conn.cursor() as cursor:
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS employees (
                        emp_id VARCHAR(50) PRIMARY KEY,
                        name VARCHAR(100) NOT NULL,
                        department VARCHAR(100) NOT NULL,
                        role VARCHAR(100) NOT NULL,
                        salary DOUBLE NOT NULL
                    )
                """)
                cursor.execute("SELECT COUNT(*) AS total FROM employees")
                if cursor.fetchone()["total"] == 0:
                    cursor.executemany(
                        "INSERT INTO employees (emp_id, name, department, role, salary) VALUES (%s, %s, %s, %s, %s)",
                        [
                            ("E101", "Aarav Sharma", "Engineering", "Backend Dev", 85000.0),
                            ("E102", "Priya Nair", "HR", "HR Manager", 72000.0),
                        ],
                    )
        finally:
            conn.close()

    def find_by_id(self, emp_id: str) -> Optional[Employee]:
        conn = self._connect()
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    "SELECT emp_id, name, department, role, salary FROM employees WHERE emp_id = %s",
                    (emp_id,),
                )
                row = cursor.fetchone()
            return Employee(**row) if row else None
        finally:
            conn.close()

    def create(self, emp: Employee) -> bool:
        conn = self._connect()
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    "INSERT INTO employees (emp_id, name, department, role, salary) VALUES (%s, %s, %s, %s, %s)",
                    (emp.emp_id, emp.name, emp.department, emp.role, emp.salary),
                )
            return True
        except pymysql.err.IntegrityError:
            return False
        finally:
            conn.close()

    def read_all(self) -> list[Employee]:
        conn = self._connect()
        try:
            with conn.cursor() as cursor:
                cursor.execute("SELECT emp_id, name, department, role, salary FROM employees ORDER BY emp_id")
                rows = cursor.fetchall()
            return [Employee(**row) for row in rows]
        finally:
            conn.close()

    def update(
        self,
        emp_id: str,
        name: Optional[str] = None,
        department: Optional[str] = None,
        role: Optional[str] = None,
        salary: Optional[float] = None,
    ) -> Optional[Employee]:
        existing = self.find_by_id(emp_id)
        if not existing:
            return None

        updated_name = name if name is not None else existing.name
        updated_dept = department if department is not None else existing.department
        updated_role = role if role is not None else existing.role
        updated_salary = salary if salary is not None else existing.salary

        conn = self._connect()
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE employees
                    SET name = %s, department = %s, role = %s, salary = %s
                    WHERE emp_id = %s
                    """,
                    (updated_name, updated_dept, updated_role, updated_salary, emp_id),
                )
            return self.find_by_id(emp_id)
        finally:
            conn.close()

    def delete(self, emp_id: str) -> bool:
        conn = self._connect()
        try:
            with conn.cursor() as cursor:
                affected = cursor.execute("DELETE FROM employees WHERE emp_id = %s", (emp_id,))
            return affected > 0
        finally:
            conn.close()

# ==========================================
# 3. FastAPI Application & API Endpoints
# ==========================================
app = FastAPI(title="Employee Management System", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

manager = EmployeeManager()

@app.post("/employees", response_model=EmployeeResponse, status_code=status.HTTP_201_CREATED)
def create_employee(payload: EmployeeCreate):
    if manager.find_by_id(payload.emp_id):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Employee with ID '{payload.emp_id}' already exists.",
        )
    new_emp = Employee(payload.emp_id, payload.name, payload.department, payload.role, payload.salary)
    if not manager.create(new_emp):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Failed to create employee.")
    return new_emp.to_dict()

@app.get("/employees", response_model=list[EmployeeResponse])
def get_all_employees():
    return [emp.to_dict() for emp in manager.read_all()]

@app.get("/employees/{emp_id}", response_model=EmployeeResponse)
def get_employee(emp_id: str):
    emp = manager.find_by_id(emp_id)
    if not emp:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"No employee found with ID '{emp_id}'.")
    return emp.to_dict()

@app.patch("/employees/{emp_id}", response_model=EmployeeResponse)
def update_employee(emp_id: str, payload: EmployeeUpdate):
    updated_emp = manager.update(emp_id, payload.name, payload.department, payload.role, payload.salary)
    if not updated_emp:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"No employee found with ID '{emp_id}'.")
    return updated_emp.to_dict()

@app.delete("/employees/{emp_id}", status_code=status.HTTP_200_OK)
def delete_employee(emp_id: str):
    if not manager.delete(emp_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"No employee found with ID '{emp_id}'.")
    return {"message": f"Employee '{emp_id}' deleted successfully."}

# ==========================================
# 4. Serve Frontend Static Files
# ==========================================
@app.get("/")
@app.get("/")
def serve_frontend():
    return FileResponse("index.html")

app.mount("/", StaticFiles(directory="."), name="static")
