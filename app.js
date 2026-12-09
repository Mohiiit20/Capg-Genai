const API_BASE_URL = "/employees";


// DOM Elements
const form = document.getElementById("employee-form");
const formTitle = document.getElementById("form-title");
const submitBtn = document.getElementById("submit-btn");
const cancelBtn = document.getElementById("cancel-btn");
const statusBanner = document.getElementById("status-banner");
const tableBody = document.getElementById("employee-table-body");

const empIdInput = document.getElementById("emp_id");
const nameInput = document.getElementById("name");
const deptInput = document.getElementById("department");
const roleInput = document.getElementById("role");
const salaryInput = document.getElementById("salary");

const searchInput = document.getElementById("search-id");
const searchBtn = document.getElementById("search-btn");
const resetBtn = document.getElementById("reset-btn");

let isEditing = false;

// Display feedback banner
function showMessage(message, type = "success") {
  statusBanner.textContent = message;
  statusBanner.className = `banner ${type}`;
  setTimeout(() => {
    statusBanner.className = "banner hidden";
  }, 4000);
}

// Render table rows
function renderEmployees(employees) {
  tableBody.innerHTML = "";

  if (!employees || employees.length === 0) {
    tableBody.innerHTML = `<tr><td colspan="6" class="text-center">No employee records found.</td></tr>`;
    return;
  }

  employees.forEach((emp) => {
    const row = document.createElement("tr");
    row.innerHTML = `
      <td><strong>${emp.emp_id}</strong></td>
      <td>${emp.name}</td>
      <td>${emp.department}</td>
      <td>${emp.role}</td>
      <td class="text-right">${Number(emp.salary).toLocaleString("en-IN", { minimumFractionDigits: 2 })}</td>
      <td class="text-center">
        <button class="btn btn-edit" onclick="startEdit('${emp.emp_id}')">Edit</button>
        <button class="btn btn-delete" onclick="deleteEmployee('${emp.emp_id}')">Delete</button>
      </td>
    `;
    tableBody.appendChild(row);
  });
}

// 1. GET ALL EMPLOYEES
async function fetchAllEmployees() {
  try {
    const response = await fetch(API_BASE_URL);
    if (!response.ok) throw new Error("Failed to fetch employees.");
    const data = await response.json();
    renderEmployees(data);
  } catch (err) {
    showMessage(err.message, "error");
  }
}

// 2. SEARCH EMPLOYEE BY ID
async function searchEmployee() {
  const empId = searchInput.value.trim();
  if (!empId) {
    fetchAllEmployees();
    return;
  }

  try {
    const response = await fetch(`${API_BASE_URL}/${encodeURIComponent(empId)}`);
    const data = await response.json();

    if (!response.ok) {
      renderEmployees([]);
      showMessage(data.detail || "Employee not found.", "error");
      return;
    }

    renderEmployees([data]);
  } catch (err) {
    showMessage("Error searching employee.", "error");
  }
}

// 3. CREATE OR UPDATE EMPLOYEE
form.addEventListener("submit", async (e) => {
  e.preventDefault();

  const empId = empIdInput.value.trim();
  const payload = {
    name: nameInput.value.trim(),
    department: deptInput.value.trim(),
    role: roleInput.value.trim(),
    salary: parseFloat(salaryInput.value),
  };

  try {
    let response;
    if (isEditing) {
      // PATCH /employees/{emp_id}
      response = await fetch(`${API_BASE_URL}/${encodeURIComponent(empId)}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
    } else {
      // POST /employees
      response = await fetch(API_BASE_URL, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ emp_id: empId, ...payload }),
      });
    }

    const data = await response.json();

    if (!response.ok) {
      throw new Error(data.detail || "Operation failed.");
    }

    showMessage(
      isEditing
        ? `Employee ${empId} updated successfully!`
        : `Employee ${data.name} added successfully!`,
      "success"
    );

    resetForm();
    fetchAllEmployees();
  } catch (err) {
    showMessage(err.message, "error");
  }
});

// Populate form for editing
async function startEdit(empId) {
  try {
    const response = await fetch(`${API_BASE_URL}/${encodeURIComponent(empId)}`);
    const emp = await response.json();
    if (!response.ok) throw new Error(emp.detail || "Could not load employee.");

    isEditing = true;
    empIdInput.value = emp.emp_id;
    empIdInput.disabled = true; // Primary key cannot be changed
    nameInput.value = emp.name;
    deptInput.value = emp.department;
    roleInput.value = emp.role;
    salaryInput.value = emp.salary;

    formTitle.textContent = `Edit Employee (${emp.emp_id})`;
    submitBtn.textContent = "Update Employee";
    cancelBtn.classList.remove("hidden");
    window.scrollTo({ top: 0, behavior: "smooth" });
  } catch (err) {
    showMessage(err.message, "error");
  }
}

// Reset form back to Add mode
function resetForm() {
  isEditing = false;
  form.reset();
  empIdInput.disabled = false;
  formTitle.textContent = "Add New Employee";
  submitBtn.textContent = "Add Employee";
  cancelBtn.classList.add("hidden");
}

// 4. DELETE EMPLOYEE
async function deleteEmployee(empId) {
  if (!confirm(`Are you sure you want to delete employee ${empId}?`)) return;

  try {
    const response = await fetch(`${API_BASE_URL}/${encodeURIComponent(empId)}`, {
      method: "DELETE",
    });
    const data = await response.json();

    if (!response.ok) {
      throw new Error(data.detail || "Failed to delete employee.");
    }

    showMessage(data.message, "success");
    if (isEditing && empIdInput.value === empId) resetForm();
    fetchAllEmployees();
  } catch (err) {
    showMessage(err.message, "error");
  }
}

// Event Listeners
cancelBtn.addEventListener("click", resetForm);
searchBtn.addEventListener("click", searchEmployee);
resetBtn.addEventListener("click", () => {
  searchInput.value = "";
  fetchAllEmployees();
});
searchInput.addEventListener("keyup", (e) => {
  if (e.key === "Enter") searchEmployee();
});

// Load initial employee list on page load
fetchAllEmployees();
