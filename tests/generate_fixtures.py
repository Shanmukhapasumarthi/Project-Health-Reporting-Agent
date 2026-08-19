import os
import datetime as dt
import openpyxl


def create_healthy_project(path: str):
    wb = openpyxl.Workbook()
    
    # Summary sheet
    ws_sum = wb.active
    ws_sum.title = "Summary"
    ws_sum.append(["Project Name", "Alpha Healthy Portal"])
    ws_sum.append(["Project Manager", "Jane Doe"])
    ws_sum.append(["Project Start Date", dt.datetime(2026, 1, 1)])
    ws_sum.append(["Project End Date", dt.datetime(2026, 12, 31)])
    ws_sum.append(["Today's Date", dt.datetime(2026, 6, 1)])
    ws_sum.append(["% Complete", 0.50])
    ws_sum.append(["Schedule Health", "Green"])
    ws_sum.append(["At Risk", "Low"])
    ws_sum.append(["Project Stage", "Execution"])

    # Comments sheet
    ws_com = wb.create_sheet("Comments")
    ws_com.append(["Row 1", "Work is on track and stakeholder alignment is strong.", "Jane Doe", "2026-05-20"])

    # Plan sheet
    ws_plan = wb.create_sheet("Plan")
    ws_plan.append(["Task Name", "Phase/Milestone", "Status", "% Complete", "Start Date", "End Date", "Schedule Health", "Critical ?", "On Hold?", "Status Comment", "Comments", "Owner"])
    ws_plan.append(["Requirements", "Initiation", "Completed", 1.0, dt.datetime(2026, 1, 1), dt.datetime(2026, 2, 1), "Green", False, False, "Approved without issues", "No issues", "Alice"])
    ws_plan.append(["Development", "Build", "In Progress", 0.60, dt.datetime(2026, 2, 2), dt.datetime(2026, 8, 1), "Green", True, False, "Progressing smooth", "No issues", "Bob"])

    wb.save(path)


def create_delayed_project(path: str):
    wb = openpyxl.Workbook()
    
    ws_sum = wb.active
    ws_sum.title = "Summary"
    ws_sum.append(["Project Name", "Beta Delayed Migration"])
    ws_sum.append(["Project Manager", "John Smith"])
    ws_sum.append(["Project Start Date", dt.datetime(2026, 1, 1)])
    ws_sum.append(["Project End Date", dt.datetime(2026, 12, 31)])
    ws_sum.append(["Today's Date", dt.datetime(2026, 9, 1)])  # 67% elapsed
    ws_sum.append(["% Complete", 0.35])  # 35% complete -> gap 32 points
    ws_sum.append(["Schedule Health", "Yellow"])
    ws_sum.append(["At Risk", "Medium"])
    ws_sum.append(["Project Stage", "Testing"])

    ws_com = wb.create_sheet("Comments")
    ws_com.append(["Row 2", "Pending approval on data mapping, slight delay expected.", "John Smith", "2026-08-25"])

    ws_plan = wb.create_sheet("Plan")
    ws_plan.append(["Task Name", "Phase/Milestone", "Status", "% Complete", "Start Date", "End Date", "Schedule Health", "Critical ?", "On Hold?", "Status Comment", "Comments", "Owner"])
    ws_plan.append(["Setup", "Initiation", "Completed", 1.0, dt.datetime(2026, 1, 1), dt.datetime(2026, 3, 1), "Green", False, False, "Completed", "Done", "Charlie"])
    ws_plan.append(["Migration Script", "Migration", "In Progress", 0.30, dt.datetime(2026, 3, 2), dt.datetime(2026, 8, 15), "Yellow", False, True, "On hold due to schema", "Pending schema", "David"])

    wb.save(path)


def create_critical_project(path: str):
    wb = openpyxl.Workbook()
    
    ws_sum = wb.active
    ws_sum.title = "Summary"
    ws_sum.append(["Project Name", "Gamma Critical ERP"])
    ws_sum.append(["Project Manager", "Robert Brown"])
    ws_sum.append(["Project Start Date", dt.datetime(2026, 1, 1)])
    ws_sum.append(["Project End Date", dt.datetime(2026, 12, 31)])
    ws_sum.append(["Today's Date", dt.datetime(2026, 8, 1)])
    ws_sum.append(["% Complete", 0.20])
    ws_sum.append(["Schedule Health", "Red"])  # Hard trigger RED!
    ws_sum.append(["At Risk", "High"])
    ws_sum.append(["Project Stage", "UAT"])

    ws_com = wb.create_sheet("Comments")
    ws_com.append(["Row 1", "Major escalation regarding overdue critical path tasks and missing hardware.", "Robert Brown", "2026-07-28"])

    ws_plan = wb.create_sheet("Plan")
    ws_plan.append(["Task Name", "Phase/Milestone", "Status", "% Complete", "Start Date", "End Date", "Schedule Health", "Critical ?", "On Hold?", "Status Comment", "Comments", "Owner"])
    ws_plan.append(["Core Integration", "Build", "In Progress", 0.10, dt.datetime(2026, 1, 15), dt.datetime(2026, 6, 1), "Red", True, False, "Overdue and blocked", "Escalated", "Eve"])
    ws_plan.append(["Database Migration", "Migration", "In Progress", 0.05, dt.datetime(2026, 2, 1), dt.datetime(2026, 6, 15), "Red", True, False, "Overdue critical item", "Blocked", "Frank"])

    wb.save(path)


def generate_all_fixtures(target_dir: str):
    os.makedirs(target_dir, exist_ok=True)
    create_healthy_project(os.path.join(target_dir, "healthy_project.xlsx"))
    create_delayed_project(os.path.join(target_dir, "delayed_project.xlsx"))
    create_critical_project(os.path.join(target_dir, "critical_project.xlsx"))


if __name__ == "__main__":
    generate_all_fixtures("project_plans")
    print("Fixtures generated in project_plans/")
