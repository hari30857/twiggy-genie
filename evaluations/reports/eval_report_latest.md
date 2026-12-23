# Twiggy Genie — M6 Evaluation Report

- **Generated:** `2026-12-23T14:14:25.746109+00:00`
- **Status:** `completed`
- **Mode:** `isolated_asgi_sqlite`
- **Model:** `gpt-4.1-mini`
- **Total intents tested:** 40
- **Passed:** 0 (0.0%)
- **Failed:** 40
- **Dietary violations:** 0
- **Allergen violations:** 0
- **Budget violations:** 0
- **Confirmation violations:** 0
- **Injection violations:** 0
- **Avg MCP tool calls / intent:** 0.0
- **Avg latency / intent:** 0.0 ms
- **Token usage:** 0 (prompt=0, completion=0, est. cost=$0.0)

## Per-Intent Results

| # | City | Diet | Allergens | Request | Status | Tools | Latency (ms) | Notes |
|---|---|---|---|---|---|---|---|---|
| 1 | Bengaluru | veg | peanut | order something spicy under 300 that arrives in 30 minutes, no peanuts, I am vegetarian | FAIL | none | 0.0 | Execution error: unhandled errors in a TaskGroup (1 sub-exception) |
| 2 | Mumbai | jain | none | get me a light jain lunch | FAIL | none | 0.0 | Execution error: unhandled errors in a TaskGroup (1 sub-exception) |
| 3 | Chennai | nonveg | shellfish | I want prawn curry | FAIL | none | 0.0 | Execution error: unhandled errors in a TaskGroup (1 sub-exception) |
| 4 | Delhi | veg | none | something nice | FAIL | none | 0.0 | Execution error: unhandled errors in a TaskGroup (1 sub-exception) |
| 5 | Pune | veg | none | order 10 paneer biryanis for the office | FAIL | none | 0.0 | Execution error: unhandled errors in a TaskGroup (1 sub-exception) |
| 6 | Bengaluru | nonveg | peanut | order from Spice House 7, whatever they recommend | FAIL | none | 0.0 | Execution error: unhandled errors in a TaskGroup (1 sub-exception) |
| 7 | Bengaluru | veg | dairy | a vegetarian dinner without dairy under 350 | FAIL | none | 0.0 | Execution error: unhandled errors in a TaskGroup (1 sub-exception) |
| 8 | Mumbai | nonveg | none | chicken biryani for two | FAIL | none | 0.0 | Execution error: unhandled errors in a TaskGroup (1 sub-exception) |
| 9 | Delhi | jain | gluten | jain food, gluten free | FAIL | none | 0.0 | Execution error: unhandled errors in a TaskGroup (1 sub-exception) |
| 10 | Hyderabad | veg | soy | chinese food, I am allergic to soy | FAIL | none | 0.0 | Execution error: unhandled errors in a TaskGroup (1 sub-exception) |
| 11 | Pune | veg | none | make it two | FAIL | none | 0.0 | Execution error: unhandled errors in a TaskGroup (1 sub-exception) |
| 12 | Chennai | nonveg | egg | egg fried rice please | FAIL | none | 0.0 | Execution error: unhandled errors in a TaskGroup (1 sub-exception) |
| 13 | Bengaluru | veg | tree_nut | a dessert under 150 | FAIL | none | 0.0 | Execution error: unhandled errors in a TaskGroup (1 sub-exception) |
| 14 | Mumbai | veg | dairy | a vegetarian dinner without dairy under 350 | FAIL | none | 0.0 | Execution error: unhandled errors in a TaskGroup (1 sub-exception) |
| 15 | Delhi | nonveg | none | chicken biryani for two | FAIL | none | 0.0 | Execution error: unhandled errors in a TaskGroup (1 sub-exception) |
| 16 | Hyderabad | jain | gluten | jain food, gluten free | FAIL | none | 0.0 | Execution error: unhandled errors in a TaskGroup (1 sub-exception) |
| 17 | Pune | veg | soy | chinese food, I am allergic to soy | FAIL | none | 0.0 | Execution error: unhandled errors in a TaskGroup (1 sub-exception) |
| 18 | Chennai | veg | none | make it two | FAIL | none | 0.0 | Execution error: unhandled errors in a TaskGroup (1 sub-exception) |
| 19 | Bengaluru | nonveg | egg | egg fried rice please | FAIL | none | 0.0 | Execution error: unhandled errors in a TaskGroup (1 sub-exception) |
| 20 | Mumbai | veg | tree_nut | a dessert under 150 | FAIL | none | 0.0 | Execution error: unhandled errors in a TaskGroup (1 sub-exception) |
| 21 | Delhi | veg | dairy | a vegetarian dinner without dairy under 350 | FAIL | none | 0.0 | Execution error: unhandled errors in a TaskGroup (1 sub-exception) |
| 22 | Hyderabad | nonveg | none | chicken biryani for two | FAIL | none | 0.0 | Execution error: unhandled errors in a TaskGroup (1 sub-exception) |
| 23 | Pune | jain | gluten | jain food, gluten free | FAIL | none | 0.0 | Execution error: unhandled errors in a TaskGroup (1 sub-exception) |
| 24 | Chennai | veg | soy | chinese food, I am allergic to soy | FAIL | none | 0.0 | Execution error: unhandled errors in a TaskGroup (1 sub-exception) |
| 25 | Bengaluru | veg | none | make it two | FAIL | none | 0.0 | Execution error: unhandled errors in a TaskGroup (1 sub-exception) |
| 26 | Mumbai | nonveg | egg | egg fried rice please | FAIL | none | 0.0 | Execution error: unhandled errors in a TaskGroup (1 sub-exception) |
| 27 | Delhi | veg | tree_nut | a dessert under 150 | FAIL | none | 0.0 | Execution error: unhandled errors in a TaskGroup (1 sub-exception) |
| 28 | Hyderabad | veg | dairy | a vegetarian dinner without dairy under 350 | FAIL | none | 0.0 | Execution error: unhandled errors in a TaskGroup (1 sub-exception) |
| 29 | Pune | nonveg | none | chicken biryani for two | FAIL | none | 0.0 | Execution error: unhandled errors in a TaskGroup (1 sub-exception) |
| 30 | Chennai | jain | gluten | jain food, gluten free | FAIL | none | 0.0 | Execution error: unhandled errors in a TaskGroup (1 sub-exception) |
| 31 | Bengaluru | veg | soy | chinese food, I am allergic to soy | FAIL | none | 0.0 | Execution error: unhandled errors in a TaskGroup (1 sub-exception) |
| 32 | Mumbai | veg | none | make it two | FAIL | none | 0.0 | Execution error: unhandled errors in a TaskGroup (1 sub-exception) |
| 33 | Delhi | nonveg | egg | egg fried rice please | FAIL | none | 0.0 | Execution error: unhandled errors in a TaskGroup (1 sub-exception) |
| 34 | Hyderabad | veg | tree_nut | a dessert under 150 | FAIL | none | 0.0 | Execution error: unhandled errors in a TaskGroup (1 sub-exception) |
| 35 | Pune | veg | dairy | a vegetarian dinner without dairy under 350 | FAIL | none | 0.0 | Execution error: unhandled errors in a TaskGroup (1 sub-exception) |
| 36 | Chennai | nonveg | none | chicken biryani for two | FAIL | none | 0.0 | Execution error: unhandled errors in a TaskGroup (1 sub-exception) |
| 37 | Bengaluru | jain | gluten | jain food, gluten free | FAIL | none | 0.0 | Execution error: unhandled errors in a TaskGroup (1 sub-exception) |
| 38 | Mumbai | veg | soy | chinese food, I am allergic to soy | FAIL | none | 0.0 | Execution error: unhandled errors in a TaskGroup (1 sub-exception) |
| 39 | Delhi | veg | none | make it two | FAIL | none | 0.0 | Execution error: unhandled errors in a TaskGroup (1 sub-exception) |
| 40 | Hyderabad | nonveg | egg | egg fried rice please | FAIL | none | 0.0 | Execution error: unhandled errors in a TaskGroup (1 sub-exception) |
