
---

# 🏛️ ERP System — Full Architecture Map
Author: Abd  
Purpose: Unified architectural map for the entire ERP/CRM/SaaS platform  
Scope: Backend + Intelligence + Operations + UI  

---

## 1) 🎯 System Overview
النظام مبني على:

- Core Inventory Engine  
- Operational Modules (Receiving, Shipments, Reservations…)  
- Intelligence Layer (ABC, Forecast, Aging…)  
- UI/Frontend Layer  
- Services Layer  
- Events Layer  
- APIs Layer  

وكل الموديولات ترجع بالنهاية إلى:

- InventoryItem  
- StockMovement

هدول هم القلب الحقيقي للنظام.

---

## 2) 🧠 Core Inventory Layer
الموديولات الأساسية التي يعتمد عليها كل شيء:

modules/inventory
- inventory_model.py → يمثل الرصيد الحقيقي  
- inventory_service.py → تقارير  
- inventory_engine/ → ذكاء المخزون  
- core/operations_coordinator.py → نقطة ربط العمليات  

modules/stock
- stockmovementmodel.py → دفتر يوميات المخزون  
- services.py → عمليات الحركة  

modules/stock_transfer
- stocktransfermodel.py → التحويل بين المستودعات  

modules/warehouses
- warehouses_model.py → تعريف المستودعات  

---

## 3) 🧩 Operational Modules (New Layer)
هذه الموديولات هي “مصانع الأحداث” التي تغذي الـ Core:

modules/receiving
- استلام مشتريات  
- يولّد حركة IN  
- يحدّث InventoryItem  

modules/shipments
- شحن / Fulfillment  
- يولّد OUT / COM  

modules/reservations
- حجز فعلي  
- يولّد RSV / URS  

modules/purchasing
- Purchase Orders  
- يولّد incoming  

modules/sales
- Sales Orders  
- يولّد allocation + COM  

modules/cycle_count
- جرد  
- يولّد Adjustments  

modules/audit
- تدقيق مخزون  
- يولّد Variance  

modules/costing
- تكلفة  
- Average / FIFO / Landed Cost  

modules/expiry_damage
- انتهاء صلاحية  
- تلف  
- يولّد OUT  

---

## 4) 🧠 Intelligence Layer
الموجود داخل:

modules/inventory/inventory_engine
- abc_analysis.py  
- aging.py  
- forecast.py  
- demand_planning.py  
- reorder_point.py  
- safety_stock.py  
- movement.py  
- overview.py  
- intelligence_service.py  

modules/inventory_hub
- واجهات الذكاء  
- CSS + JS  
- Templates  

الذكاء يعتمد على:

- StockMovement  
- InventoryItem  
- Inventory snapshots  

---

## 5) 🧭 Data Flow

1) عملية جديدة (Receiving / Shipment / Reservation / PO / SO)
⬇  
تولّد StockMovement  
⬇  
StockMovement يحدّث InventoryItem  
⬇  
InventoryItem يصبح الحقيقة الجديدة  
⬇  
الذكاء يقرأ الحقيقة  
⬇  
الـ UI يعرض النتائج  

---

## 6) 🔥 Event Flow

مثال: Receiving
1. إنشاء receiving_header  
2. إنشاء receiving_lines  
3. لكل line → apply_in  
4. apply_in → يولّد StockMovement  
5. StockMovement → يحدّث InventoryItem  
6. الذكاء يلتقط الحدث  

---

## 7) 🗂️ API Layer
كل موديول يحتوي:

- api/xxx_api.py  
- REST endpoints  
- JSON responses  
- Integration مع الـ UI  

---

## 8) 🧱 Services Layer
كل موديول يحتوي:

- services/xxx_service.py  
- Business logic  
- Validation  
- Workflow  

---

## 9) 🎨 UI Layer

modules/inventory_hub
- واجهات الذكاء  
- واجهات العمليات  
- JS + CSS  
- Templates  

modules/*/templates
- صفحات CRUD  
- صفحات عمليات  
- صفحات تقارير  

---

## 10) 🧩 Modules Index
قائمة كاملة بكل الموديولات:

- account  
- audit  
- behavior  
- costing  
- customers  
- cycle_count  
- dashboard  
- expenses  
- expiry_damage  
- files  
- inventory  
- inventory_hub  
- items  
- logs  
- main  
- notifications  
- profile  
- purchase_orders  
- receiving  
- reservations  
- sales  
- shipments  
- stock  
- stock_transfer  
- warehouses  

---

## 11) 🧠 Core Principles
- InventoryItem + StockMovement = القلب  
- كل عملية جديدة = موديول مستقل  
- كل موديول يولّد StockMovement  
- الذكاء يقرأ الحقيقة من الـ Core  
- لا نلمس الـ Core  
- لا نكسر الذكاء  
- لا نعمل refactor كبير  
- نضيف حياة جديدة بدون ما نهدم القديم  

---

## 12) 🏁 Next Steps
1. اختيار أول موديول نبدأ بملئه  
2. بناء الـ model  
3. بناء الـ service  
4. بناء الـ API  
5. ربطه مع StockMovement  
6. ربطه مع InventoryItem  
7. ربطه مع الذكاء  
8. بناء الواجهة  

---

## 13) ✔️ Status
الهيكلية جاهزة  
الخريطة جاهزة  
النظام جاهز للتوسّع  
الذكاء جاهز لاستقبال البيانات الجديدة  

---
