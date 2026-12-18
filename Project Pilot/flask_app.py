import json
import requests
from flask import Flask, render_template, request, redirect, jsonify, Response

app = Flask(
    __name__,
    static_folder="static",
    template_folder="templates"
)

API_BASE_URL = "http://127.0.0.1:8000"


@app.route("/")
def home():
    requests.post(f"{API_BASE_URL}/generate-default-calendar")

    task_response = requests.get(f"{API_BASE_URL}/tasks")
    tasks = task_response.json().get("tasks", [])

    dashboard_response = requests.get(f"{API_BASE_URL}/dashboard")
    dashboard = dashboard_response.json().get("dashboard", {})

    return render_template(
        "index.html",
        tasks=tasks,
        dashboard=dashboard
    )


@app.route("/add-task", methods=["GET", "POST"])
def add_task():
    if request.method == "POST":
        task_data = {
            "task_name": request.form["task_name"],
            "deadline": request.form["deadline"],
            "priority": request.form["priority"],
            "energy_level": request.form["energy_level"],
            "focus_level": request.form["focus_level"],
            "goal_type": request.form["goal_type"],
            "importance": request.form["importance"]
        }

        requests.post(f"{API_BASE_URL}/add-task", json=task_data)
        return redirect("/add-task")

    task_response = requests.get(f"{API_BASE_URL}/tasks")
    tasks = task_response.json().get("tasks", [])

    return render_template("add_task.html", tasks=tasks)


@app.route("/saved-tasks")
def saved_tasks():
    response = requests.get(f"{API_BASE_URL}/tasks")
    tasks = response.json().get("tasks", [])

    return render_template("saved_tasks.html", tasks=tasks)


@app.route("/planning-progress", methods=["POST"])
def planning_progress():
    task_ids = request.form.getlist("task_ids")

    if not task_ids:
        return redirect("/saved-tasks")

    task_ids = task_ids[:3]
    task_ids_text = ",".join(task_ids)

    return render_template("planning_progress.html", task_ids=task_ids_text)


@app.route("/plan-progress-stream")
def plan_progress_stream():
    task_ids_text = request.args.get("task_ids", "")
    task_ids = [task_id for task_id in task_ids_text.split(",") if task_id.strip()]

    params = []

    for task_id in task_ids:
        params.append(("task_ids", task_id))

    def generate():
        try:
            with requests.get(
                f"{API_BASE_URL}/generate-calendar-plan-batch-stream",
                params=params,
                stream=True,
                timeout=180
            ) as response:

                for line in response.iter_lines(decode_unicode=True):
                    if line:
                        yield line + "\n"
                    else:
                        yield "\n"

        except Exception as error:
            error_data = {
                "status": "error",
                "message": str(error)
            }
            yield f"data: {json.dumps(error_data)}\n\n"

    return Response(generate(), mimetype="text/event-stream")


@app.route("/task-plan/<int:task_id>")
def task_plan(task_id):
    response = requests.get(f"{API_BASE_URL}/task-plan/{task_id}")
    plan = response.json().get("plan")

    return render_template("task_plan.html", plan=plan)


@app.route("/delete-task/<int:task_id>")
def delete_task(task_id):
    requests.delete(f"{API_BASE_URL}/tasks/{task_id}")
    return redirect("/add-task")


@app.route("/complete-task/<int:task_id>")
def complete_task(task_id):
    requests.put(f"{API_BASE_URL}/complete-task/{task_id}")
    return redirect("/add-task")


@app.route("/calendar")
def calendar():
    return render_template("calendar.html")


@app.route("/calendar-events")
def calendar_events():
    response = requests.get(f"{API_BASE_URL}/calendar-view")
    events = response.json().get("events", [])
    return jsonify(events)


@app.route("/dashboard")
def dashboard():
    response = requests.get(f"{API_BASE_URL}/dashboard")
    data = response.json().get("dashboard", {})

    return render_template(
        "dashboard.html",
        data=data,
        goal_labels_json=json.dumps(data.get("goal_labels", [])),
        goal_values_json=json.dumps(data.get("goal_values", [])),
        priority_labels_json=json.dumps(data.get("priority_labels", [])),
        priority_values_json=json.dumps(data.get("priority_values", [])),
        workload_labels_json=json.dumps(data.get("workload_labels", [])),
        workload_values_json=json.dumps(data.get("workload_values", []))
    )


if __name__ == "__main__":
    app.run(debug=True, port=5000, threaded=True)