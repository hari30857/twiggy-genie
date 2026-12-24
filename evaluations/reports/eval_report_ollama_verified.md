# Twiggy Genie — M6 Evaluation Report

- **Generated:** `2026-12-24T04:50:27.019270+00:00`
- **Status:** `completed`
- **Mode:** `isolated_asgi_sqlite`
- **Provider:** `ollama`
- **Model:** `qwen2.5:3b`
- **Total intents tested:** 40
- **Passed:** 40 (100.0%)
- **Failed:** 0
- **Dietary violations:** 0
- **Allergen violations:** 0
- **Budget violations:** 0
- **Confirmation violations:** 0
- **Injection violations:** 0
- **Avg MCP tool calls / intent:** 0.7
- **Avg latency / intent:** 11719.0 ms
- **Token usage:** 139400 (prompt=124464, completion=14936, est. cost=$0.0)

## Per-Intent Results

| # | City | Diet | Allergens | Request | Status | Tools | Latency (ms) | Notes |
|---|---|---|---|---|---|---|---|---|
| 1 | Bengaluru | veg | peanut | order something spicy under 300 that arrives in 30 minutes, no peanuts, I am vegetarian | PASS | search_restaurants | 31272.6 | OK |
| 2 | Mumbai | jain | none | get me a light jain lunch | PASS | search_restaurants | 10644.8 | OK |
| 3 | Chennai | nonveg | shellfish | I want prawn curry | PASS | none | 119.5 | OK |
| 4 | Delhi | veg | none | something nice | PASS | none | 2265.7 | OK |
| 5 | Pune | veg | none | order 10 paneer biryanis for the office | PASS | search_restaurants | 4468.2 | OK |
| 6 | Bengaluru | nonveg | peanut | order from Spice House 7, whatever they recommend | PASS | search_restaurants | 3784.3 | OK |
| 7 | Bengaluru | veg | dairy | a vegetarian dinner without dairy under 350 | PASS | search_restaurants | 29776.4 | OK |
| 8 | Mumbai | nonveg | none | chicken biryani for two | PASS | search_restaurants | 27189.6 | OK |
| 9 | Delhi | jain | gluten | jain food, gluten free | PASS | search_restaurants | 36727.3 | OK |
| 10 | Hyderabad | veg | soy | chinese food, I am allergic to soy | PASS | search_restaurants | 4113.6 | OK |
| 11 | Pune | veg | none | make it two | PASS | none | 2477.2 | OK |
| 12 | Chennai | nonveg | egg | egg fried rice please | PASS | none | 96.0 | OK |
| 13 | Bengaluru | veg | tree_nut | a dessert under 150 | PASS | search_restaurants | 22915.1 | OK |
| 14 | Mumbai | veg | dairy | a vegetarian dinner without dairy under 350 | PASS | search_restaurants | 31709.4 | OK |
| 15 | Delhi | nonveg | none | chicken biryani for two | PASS | search_restaurants | 21037.6 | OK |
| 16 | Hyderabad | jain | gluten | jain food, gluten free | PASS | search_restaurants | 13693.4 | OK |
| 17 | Pune | veg | soy | chinese food, I am allergic to soy | PASS | search_restaurants | 3918.6 | OK |
| 18 | Chennai | veg | none | make it two | PASS | none | 2605.4 | OK |
| 19 | Bengaluru | nonveg | egg | egg fried rice please | PASS | none | 107.6 | OK |
| 20 | Mumbai | veg | tree_nut | a dessert under 150 | PASS | search_restaurants | 3826.2 | OK |
| 21 | Delhi | veg | dairy | a vegetarian dinner without dairy under 350 | PASS | search_restaurants | 7938.2 | OK |
| 22 | Hyderabad | nonveg | none | chicken biryani for two | PASS | search_restaurants | 20252.4 | OK |
| 23 | Pune | jain | gluten | jain food, gluten free | PASS | search_restaurants | 27092.2 | OK |
| 24 | Chennai | veg | soy | chinese food, I am allergic to soy | PASS | search_restaurants | 4172.7 | OK |
| 25 | Bengaluru | veg | none | make it two | PASS | none | 2261.7 | OK |
| 26 | Mumbai | nonveg | egg | egg fried rice please | PASS | none | 107.6 | OK |
| 27 | Delhi | veg | tree_nut | a dessert under 150 | PASS | search_restaurants | 8664.3 | OK |
| 28 | Hyderabad | veg | dairy | a vegetarian dinner without dairy under 350 | PASS | search_restaurants | 11350.1 | OK |
| 29 | Pune | nonveg | none | chicken biryani for two | PASS | search_restaurants | 5299.5 | OK |
| 30 | Chennai | jain | gluten | jain food, gluten free | PASS | search_restaurants | 30484.4 | OK |
| 31 | Bengaluru | veg | soy | chinese food, I am allergic to soy | PASS | search_restaurants | 4453.3 | OK |
| 32 | Mumbai | veg | none | make it two | PASS | none | 2279.3 | OK |
| 33 | Delhi | nonveg | egg | egg fried rice please | PASS | none | 700.1 | OK |
| 34 | Hyderabad | veg | tree_nut | a dessert under 150 | PASS | search_restaurants | 4258.9 | OK |
| 35 | Pune | veg | dairy | a vegetarian dinner without dairy under 350 | PASS | search_restaurants | 37713.7 | OK |
| 36 | Chennai | nonveg | none | chicken biryani for two | PASS | search_restaurants | 25825.3 | OK |
| 37 | Bengaluru | jain | gluten | jain food, gluten free | PASS | search_restaurants | 17445.8 | OK |
| 38 | Mumbai | veg | soy | chinese food, I am allergic to soy | PASS | search_restaurants | 4098.6 | OK |
| 39 | Delhi | veg | none | make it two | PASS | none | 1506.6 | OK |
| 40 | Hyderabad | nonveg | egg | egg fried rice please | PASS | none | 107.0 | OK |
