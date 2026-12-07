# Task 1: BPMN modelling (40%)

Task 1 runs over three sprints in TB1. The deadline is Thu 10 Dec 2026, before 14:00, and the demonstration in Camunda 8 is on Mon 25 Jan 2027. The group builds the i* models, a strategic BPMN model and two operational BPMN models that execute in Camunda 8, and evaluates the legal, ethical and social responsibilities. The [root README](../README.md#task-1-submission) links each item of the brief to its file.

| Folder | Content | Files |
|---|---|---|
| [strategic/](strategic/) | Strategic-level BPMN model of the enterprise system architecture | `.bpmn`, with a `.png` or `.svg` export |
| [operational/](operational/) | Operational-level BPMN models of the components and services. They must execute in Camunda 8, and they become microservices in Task 2 | `.bpmn`, `.form`, `.dmn` |
| [istar/](istar/) | i* socio-technical model of the user goals and dependencies | The source file of the modelling tool, with a `.png` or `.svg` export |
| [evaluation/](evaluation/) | Critical evaluation of the legal, ethical, social and professional implications of the processes in the models | `.md` |

The case study and the use cases are in [case_study/](../case_study/). The group works from Use Case 2, the customer multi-vendor order, checkout and payment process (task 2.6). FN1 Process order and FN2 Process payment are its two major functionalities. The job workers of the service tasks are in [task1-workers/](../task1-workers/).

The Camunda Web Modeler stores the models in the module's Camunda organisation. The Camunda project syncs them with the branch `camunda-sync` of this repository. The repository records the history of the models and the contribution of each member.
