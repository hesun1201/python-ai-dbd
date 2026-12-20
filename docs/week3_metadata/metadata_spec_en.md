# AI-Ready Metadata Specification (v1)

## 1. Overview
This document serves as the single source of truth for the HR business domain (emp, dept, bonus). It is explicitly designed for AI Agents and LLMs to generate accurate SQL queries, avoiding common hallucinations and logical misinterpretations.

## 2. Core Tables & Semantics

### 2.1 Table: `emp` (Employee Master)
- **Business Meaning**: Contains current employee records, including their job roles, reporting lines, and base compensation.
- **State**: It represents a real-time snapshot of the current workforce. 

### 2.2 Table: `dept` (Department Master)
- **Business Meaning**: Contains department-level metadata. Every department has a unique identifier and a physical location.

### 2.3 Table: `bonus` (Historical Bonus Ledger)
- **Business Meaning**: A historical ledger recording when employees received specific bonuses. 
- **State**: This is an append-only historical log, NOT a real-time snapshot. An employee might receive multiple bonuses, or none at all.

## 3. Key Enumerations (CRITICAL)
AI Agents must strictly use the following exact values for filtering. Do not guess.

- **`dept.deptno` (Department ID)**:
  - `10` = ACCOUNTING
  - `20` = RESEARCH
  - `30` = SALES
  - `40` = OPERATIONS
- **`emp.job` (Job Role)**:
  - `CLERK`, `SALESMAN`, `MANAGER`, `ANALYST`, `PRESIDENT`. (Note: Values are strictly UPPERCASE).

## 4. Pitfalls & Business Rules (Context Gaps)

**WARNING**: The following business rules are frequently misunderstood by LLMs. Read carefully before generating SQL.

### Rule 1: The `bonus` join trap (Missing Foreign Key)
The `bonus` table DOES NOT contain a `deptno` or `empno` column. It only has `ename` (Employee Name). Therefore, to join `emp` and `bonus`, you MUST use `emp.ename = bonus.ename`. Never attempt to join using `empno`.

### Rule 2: Commission (`comm`) vs. Base Salary (`sal`)
The `emp.comm` column is nullable. For roles like `CLERK` or `ANALYST`, `comm` is `NULL`. When calculating total compensation, treat `NULL` as `0` (e.g., `COALESCE(comm, 0) + sal`). However, when calculating the "average commission rate", exclude `NULL` values to avoid skewed data.

**Total Compensation Definition**: Total Compensation = `sal + COALESCE(comm, 0)`. It **DOES NOT** include `bonus` (append-only historical ledger, not part of recurring compensation). If a user asks about "total package including bonus", respond with INSUFFICIENT CONTEXT.

**Disambiguation — "average commission"**: Always means "average commission **amount**". Use `AVG(comm)` (SQL AVG automatically excludes NULL). If user explicitly says "commission **rate**", respond with INSUFFICIENT CONTEXT — no rate column exists in schema.

### Rule 3: Headcount Exclusion Rule
When the user asks for "headcount" or "number of employees" **in a department**, you MUST exclude the `PRESIDENT` role. The business considers the President as a corporate-level figure, not department headcount.

**Scope clarification**: This exclusion applies to **per-department** headcount **only**. For **company-wide** headcount, PRESIDENT IS counted (total = all rows in `emp`). PRESIDENT's `deptno` in this dataset is `10`.

### Rule 4: Department 40 Reality Check
Department 40 (`OPERATIONS`) exists in the `dept` table, but currently has ZERO employees assigned. If a user asks to list employees in OPERATIONS, you MUST state explicitly that the department currently has no employees BEFORE providing the SQL.

## 5. Join Paths
- **`emp` to `dept`**: `emp.deptno = dept.deptno` (Many-to-One)
- **`emp` to `bonus`**: `emp.ename = bonus.ename` (One-to-Many, join via Name, NOT ID)

**Constraint — `ename` uniqueness**: `emp.ename` is **assumed unique** for join purposes in this dataset. Because `ename` is a text field, not a primary key, verify with `SELECT ename, COUNT(*) FROM emp GROUP BY ename HAVING COUNT(*) > 1` before production use. If duplicates exist, `emp ⋈ bonus` will produce cartesian products.

## 6. DDL Appendix (Schema Definitions)
```sql
CREATE TABLE dept (
    deptno INT PRIMARY KEY,
    dname VARCHAR(14),
    loc VARCHAR(13)
);

CREATE TABLE emp (
    empno INT PRIMARY KEY,
    ename VARCHAR(10),
    job VARCHAR(9),
    mgr INT,
    hiredate DATE,
    sal NUMERIC(7,2),
    comm NUMERIC(7,2),
    deptno INT REFERENCES dept(deptno)
);

CREATE TABLE bonus (
    ename VARCHAR(10),
    job VARCHAR(9),
    sal NUMERIC(7,2),
    comm NUMERIC(7,2)
);