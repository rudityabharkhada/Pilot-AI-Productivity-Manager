README.md

Project Pilot – AI Productivity Manager

Overview

Project Pilot is an AI-driven productivity management application designed to help users organize tasks, improve focus, reduce workload overwhelm, and manage time effectively through intelligent planning and adaptive scheduling.

The system combines:

* AI-powered micro-planning
* Intelligent task prioritization
* Calendar gap detection
* Productivity analytics
* Real-time scheduling support
* Focus-oriented recommendations

Unlike traditional task management systems that only store tasks, Project Pilot converts productivity guidance into executable calendar-based action plans.

⸻

Problem Statement

In modern academic and professional environments, users often struggle with:

* Overwhelming task lists
* Poor time estimation
* Inconsistent focus levels
* Lack of structured planning
* Static productivity tools
* Manual scheduling fatigue

Most productivity tools require users to manually prioritize tasks and allocate schedules. They fail to adapt to changing workloads, focus levels, and deadlines.

Project Pilot addresses these challenges using Artificial Intelligence and automated scheduling.

⸻

Project Objectives

The main objectives of the system are:

* Capture user tasks and productivity context
* Generate AI-powered micro-steps
* Estimate task effort and duration
* Prioritize tasks intelligently
* Detect free calendar gaps automatically
* Book optimized work sessions
* Provide productivity recommendations
* Improve planning and execution behaviour

⸻

Key Features

Task Management

* Add tasks
* Update tasks
* Delete tasks
* Mark tasks complete
* Store deadlines and priorities

AI Productivity Planning

* AI-generated micro-step breakdowns
* Estimated duration calculation
* Priority scoring
* Focus guidance
* Productivity recommendations

Smart Scheduling Engine

* Calendar gap detection
* Automatic session booking
* Collision avoidance
* Schedule balancing
* Fixed-event handling

Dashboard Analytics

* Total tasks
* Completed tasks
* Pending tasks
* Planned sessions
* Goal distribution
* Productivity insights

Logging System

* API request logging
* Database operation logging
* AI workflow tracking
* Error monitoring
* Scheduling logs

⸻

Technology Stack

Technology	Purpose
Python	Core programming language
FastAPI	Backend API framework
Flask	Frontend rendering
PostgreSQL	Relational database
Gemini AI	AI productivity planning
Pydantic	Validation layer
Psycopg2	PostgreSQL connectivity
HTML/CSS	Frontend UI
FullCalendar	Calendar visualization
Logging Module	Server logging
Pytest	Testing framework

⸻

-------------------------------------------------------

# Database Architecture Flow

USER
↓
FLASK FRONTEND
↓
FASTAPI ROUTES
↓
PYDANTIC VALIDATION
↓
SERVICE LAYER / BUSINESS LOGIC
↓
POSTGRESQL DATABASE
↓
AI RECOMMENDATION STORAGE
↓
SCHEDULING ENGINE
↓
PLANNED TASK INSERTION
↓
DASHBOARD ANALYTICS
↓
FULLCALENDAR UI DISPLAY

---

# Database Workflow of the Project

## Task Creation Workflow

User enters:
- task name
- deadline
- priority
- focus level
- energy level

↓  

Flask frontend sends request to FastAPI.

↓  

Pydantic validates:
- required fields
- datatypes
- date format

↓  

Task data inserted into:
tasks table

↓  

Dashboard updates automatically.

---

## AI Planning Workflow

User clicks:
Generate AI Plan

↓  

Task fetched from:
tasks table

↓  

Task details sent to Gemini AI.

↓  

Gemini generates:
- micro-steps
- estimated duration
- focus guidance
- priority score
- productivity recommendations

↓  

AI recommendations stored in:
ai_recommendations table

↓  

AI estimated minutes and scores updated in:
tasks table

---

## Scheduling Engine Workflow

Scheduling engine scans:
calendar_events table

↓  

Detects:
- occupied slots
- free gaps
- fixed events
- conflicts

↓  

Finds optimized time windows.

↓  

Creates executable work sessions.

↓  

Planned sessions inserted into:
planned_tasks table

↓  

Calendar updates dynamically.

---

## Dashboard Analytics Workflow

Dashboard service performs:
aggregation SQL queries

↓  

Calculates:
- total tasks
- completed tasks
- pending tasks
- planned sessions
- productivity insights

↓  

Dashboard cards and charts rendered.

---

## Logging Workflow

User action occurs

↓  

API request logged

↓  

Database operation logged

↓  

AI workflow logged

↓  

Scheduling operation logged

↓  

Errors and exceptions logged

↓  

Logs stored in:
logs/server.log

---

# Database Table Relationships

tasks
↓
linked to
↓
planned_tasks

tasks
↓
linked to
↓
ai_recommendations

calendar_events
↓
used by
↓
scheduling engine

planned_tasks
↓
displayed in
↓
calendar dashboard

---

# Core Data Flow of the System

TASK INPUT
↓
VALIDATION
↓
DATABASE STORAGE
↓
AI PROCESSING
↓
PRIORITY SCORING
↓
SCHEDULING
↓
CALENDAR INSERTION
↓
ANALYTICS
↓
USER DASHBOARD


-------------------------------------------------------

# Database Structure and Constraints

## Database: project_pilot

The project uses PostgreSQL as the relational database management system.

The database stores:
- user tasks
- planned sessions
- AI recommendations
- calendar events
- analytics-related information

---

# Table: tasks

Stores all user task information.

## SQL Structure

CREATE TABLE tasks (
    task_id SERIAL PRIMARY KEY,
    task_name VARCHAR(255) NOT NULL,
    deadline DATE NOT NULL,
    priority VARCHAR(50) NOT NULL,
    energy_level VARCHAR(50),
    focus_level VARCHAR(50),
    goal_type VARCHAR(100),
    importance INTEGER,
    status VARCHAR(50) DEFAULT 'Pending',
    ai_estimated_minutes INTEGER,
    priority_score INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

---

## Constraints Used

| Constraint | Purpose |
|---|---|
| PRIMARY KEY | uniquely identifies each task |
| NOT NULL | prevents empty critical fields |
| DEFAULT | automatically sets default status and timestamp |

---

# Table: planned_tasks

Stores AI-generated planned work sessions.

## SQL Structure

CREATE TABLE planned_tasks (
    plan_id SERIAL PRIMARY KEY,
    task_id INTEGER REFERENCES tasks(task_id) ON DELETE CASCADE,
    micro_step TEXT,
    start_time TIMESTAMP NOT NULL,
    end_time TIMESTAMP NOT NULL
);

---

## Constraints Used

| Constraint | Purpose |
|---|---|
| PRIMARY KEY | uniquely identifies planned session |
| FOREIGN KEY | links planned session to tasks table |
| ON DELETE CASCADE | removes planned sessions if task deleted |
| NOT NULL | prevents invalid scheduling data |

---

# Table: calendar_events

Stores fixed and recurring events.

## SQL Structure

CREATE TABLE calendar_events (
    event_id SERIAL PRIMARY KEY,
    title VARCHAR(255) NOT NULL,
    start_time TIMESTAMP NOT NULL,
    end_time TIMESTAMP NOT NULL,
    event_type VARCHAR(50)
);

---

## Constraints Used

| Constraint | Purpose |
|---|---|
| PRIMARY KEY | uniquely identifies calendar event |
| NOT NULL | ensures valid calendar event timings |

---

# Table: ai_recommendations

Stores AI-generated recommendations and productivity guidance.

## SQL Structure

CREATE TABLE ai_recommendations (
    recommendation_id SERIAL PRIMARY KEY,
    task_id INTEGER REFERENCES tasks(task_id) ON DELETE CASCADE,
    focus_tip TEXT,
    motivation TEXT,
    recommendation_text TEXT
);

---

## Constraints Used

| Constraint | Purpose |
|---|---|
| PRIMARY KEY | uniquely identifies recommendation |
| FOREIGN KEY | links recommendation to task |
| ON DELETE CASCADE | deletes recommendations if task removed |

---

# Database Relationships

tasks
↓
linked with
↓
planned_tasks

tasks
↓
linked with
↓
ai_recommendations

calendar_events
↓
used by
↓
scheduling engine

planned_tasks
↓
displayed on
↓
calendar dashboard

---

# Database Design Features

Implemented:
- relational database structure
- primary and foreign key relationships
- normalized table design
- scheduling persistence
- AI recommendation storage
- automatic timestamp generation
- cascading deletion handling

---

# Why PostgreSQL Was Used

PostgreSQL was selected because it provides:
- structured relational storage
- strong SQL support
- reliable transaction handling
- scalability
- efficient querying
- support for scheduling and analytics operations

-------------------------------------------------------

System Architecture

The project follows a layered modular architecture.

Architecture Layers

Frontend Layer

Handled using Flask.
Responsible for:

* UI rendering
* Forms
* Dashboard pages
* Calendar display

Backend API Layer

Handled using FastAPI.
Responsible for:

* API routing
* Request handling
* Validation
* AI orchestration
* Scheduling logic

AI Layer

Handled using Gemini AI.
Responsible for:

* Micro-step generation
* Productivity guidance
* Time estimation
* Priority recommendations

Database Layer

Handled using PostgreSQL.
Responsible for:

* Task persistence
* Calendar storage
* Recommendation storage
* Analytics data

⸻

Workflow of the Project

Step 1 – User Adds Task

The user enters:

* Task name
* Deadline
* Priority
* Focus level
* Energy level
* Goal type

The Flask frontend sends the request to FastAPI.

⸻

Step 2 – Validation

Pydantic validates:

* Required fields
* Data types
* Date format
* Input structure

Invalid data is rejected automatically.

⸻

Step 3 – Database Storage

Validated tasks are stored in PostgreSQL.

⸻

Step 4 – AI Planning

Gemini AI receives task context.

AI generates:

* Micro-steps
* Estimated duration
* Priority score
* Focus tips
* Productivity suggestions

⸻

Step 5 – Calendar Scheduling

The scheduling engine:

* scans occupied calendar slots
* detects free gaps
* avoids conflicts
* inserts optimized sessions

⸻

Step 6 – Dashboard Update

Dashboard analytics update dynamically.

⸻

Database Design

Table: tasks

Stores all user task information.

Fields

Column	Description
task_id	Unique task identifier
task_name	Name of task
deadline	Task deadline
priority	Priority level
energy_level	User energy level
focus_level	Focus requirement
goal_type	Category of goal
importance	Importance score
status	Pending/Completed
ai_estimated_minutes	AI estimated duration
priority_score	Calculated priority score

⸻

Table: planned_tasks

Stores AI-generated scheduled sessions.

Fields

Column	Description
plan_id	Unique planned session ID
task_id	Linked task
start_time	Session start
end_time	Session end
micro_step	Planned activity

⸻

Table: calendar_events

Stores fixed and recurring calendar events.

Fields

Column	Description
event_id	Unique event ID
title	Event title
start_time	Event start
end_time	Event end
event_type	Fixed or planned

⸻

Table: ai_recommendations

Stores AI-generated recommendations.

Fields

Column	Description
recommendation_id	Unique ID
task_id	Linked task
focus_tip	Productivity guidance
motivation	Motivational suggestion
recommendation_text	AI recommendation

⸻

Sample Database Information

Sample Task Entries

| task_name | priority | status |
|—|—|
| AI Assignment | High | Pending |
| Database Revision | Medium | Completed |
| Presentation Preparation | High | Pending |

⸻

API Endpoints

Task APIs

Endpoint	Method	Purpose
/add-task	POST	Add task
/tasks	GET	Fetch tasks
/tasks/{task_id}	DELETE	Delete task
/complete-task/{task_id}	PUT	Mark task complete

⸻

AI APIs

Endpoint	Method	Purpose
/generate-calendar-plan/{task_id}	POST	Generate AI plan

⸻

Dashboard APIs

Endpoint	Method	Purpose
/dashboard-data	GET	Fetch analytics

⸻

Logging System

The project includes centralized logging.

Logging Features

* API request logs
* Database operation logs
* Scheduling logs
* Gemini API logs
* Error logs
* Server startup logs

Logging File

logs/server.log

⸻

Testing Performed

Functional Testing

* Task creation testing
* Task deletion testing
* Dashboard rendering testing
* Calendar scheduling testing
* AI recommendation testing

Validation Testing

* Invalid input testing
* Missing field testing
* Incorrect date testing

Scheduling Testing

* Collision detection testing
* Gap detection testing
* Session insertion testing

API Testing

* Route response testing
* Status code verification
* JSON response testing

⸻

Use Cases

Student Productivity Planning

Students can:

* manage assignments
* organize revision schedules
* plan study sessions
* avoid deadline overload

Professional Task Scheduling

Professionals can:

* prioritize work tasks
* manage workload
* optimize meeting-free sessions
* improve execution efficiency

AI-Based Planning Assistance

Users receive:

* task breakdowns
* productivity guidance
* focus recommendations
* structured execution plans

⸻

Important Technical Concepts Used

* FastAPI Routing
* REST APIs
* Pydantic Validation
* Async Processing
* Prompt Engineering
* Scheduling Algorithms
* Gap Detection
* Conflict Avoidance
* Logging Systems
* Database Persistence
* Modular Backend Architecture

⸻

# Use Cases Implemented in the Project

## Task Management Use Case

Users can:
- add tasks
- delete tasks
- mark tasks complete
- view saved tasks
- manage deadlines and priorities

---

## AI Productivity Planning Use Case

The system:
- sends task details to Gemini AI
- generates micro-steps
- estimates task duration
- calculates priority score
- generates productivity guidance

---

## Calendar Scheduling Use Case

The scheduling engine:
- scans calendar events
- detects free gaps
- inserts planned sessions
- avoids overlapping schedules
- manages fixed events like sleep, meals, and office timings

---

## Dashboard Analytics Use Case

Users can:
- monitor total tasks
- track completed tasks
- view pending tasks
- analyze scheduled sessions

---

## Logging and Monitoring Use Case

The system:
- logs API requests
- logs database operations
- logs AI workflow activity
- logs scheduling operations
- stores server logs in:
logs/server.log

---

# Validations Implemented in the Project

## Pydantic Validation

Implemented using:
BaseModel

Validated:
- required fields
- missing values
- invalid datatypes
- invalid request payloads

---

## Task Input Validation

Validated:
- task name should not be empty
- valid deadline input
- proper priority values
- valid focus level
- valid energy level

---

## API Validation

Handled:
- invalid request body
- invalid API payloads
- incorrect task IDs
- missing request data

---

## Database Validation

Implemented:
- try-except handling
- rollback on failures
- safe database commits
- proper connection closing

---

## Scheduling Validation

Handled:
- overlapping session prevention
- free gap verification
- valid session insertion

---

## AI Response Validation

Handled:
- invalid Gemini response
- fallback AI response
- JSON parsing safety

---

# Testing Performed in the Project

## CRUD Testing

Tested:
- task creation
- task deletion
- task completion
- task retrieval

---

## API Testing

Verified:
- route functionality
- API response structure
- status code handling

---

## Validation Testing

Tested:
- invalid dates
- missing fields
- incorrect request structures
- invalid payloads

---

## AI Workflow Testing

Tested:
- Gemini API integration
- prompt execution
- AI response parsing
- fallback AI logic

---

## Scheduling Engine Testing

Verified:
- calendar gap detection
- session insertion
- collision avoidance
- fixed event handling

---

## Dashboard Testing

Verified:
- analytics rendering
- task counts
- completed task tracking
- pending task tracking

---

## Logging Testing

Verified:
- API logs generated
- DB logs generated
- AI logs generated
- scheduling logs generated
- error logs stored

---

# Error Handling Implemented

Handled:
- database connection failures
- API exceptions
- invalid AI responses
- scheduling failures
- invalid request payloads

---

# Backend Engineering Features Implemented

Implemented:
- modular backend architecture
- service layer architecture
- centralized logging
- async AI routes
- REST API structure
- PostgreSQL persistence
- scheduling engine
- AI orchestration workflow

--------
Challenges Faced

Duplicate Scheduling

Re-generating plans created duplicate calendar sessions.

AI Variability

Gemini responses varied between executions.

Synchronization Complexity

Tasks, analytics, and calendar slots needed consistent updates.

Scheduling Constraints

Avoiding overlaps while maintaining realistic schedules was challenging.

⸻

Future Scope

Future enhancements include:

* Google Calendar synchronization
* Adaptive re-planning
* Notification system
* User learning engine
* Autonomous scheduling
* Mobile responsiveness
* OAuth integration
* Local LLM support
* Productivity tracking analytics

⸻

Conclusion

Project Pilot demonstrates how Artificial Intelligence can evolve productivity systems from static task trackers into adaptive productivity companions.

The project combines:

* AI planning
* backend engineering
* scheduling intelligence
* analytics
* database systems
* workflow orchestration

to create an intelligent productivity management solution.

