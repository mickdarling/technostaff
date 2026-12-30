"""What to buy, from whom, when, and proof that it matches the design.

``master_bom.csv`` is the source. ``python3 -m procurement`` checks it against the CAD, the wiring tables and
``docs/bom.csv``; with ``--write`` it also rebuilds the order sheets, the tables in the pages, and the prices and
weights in ``docs/bom.csv``. Nothing here can place an order.
"""
