"""Workflows de décision de CroixCap, contribué par la capacité qui les possède.

Un workflow orchestre des décisions à partir de l'état lu en base (état du cycle, plan macro,
état du jour de la salle) — il ne reçoit pas l'état en paramètre, il le lit, pour ne jamais décider
sur un état périmé. Voir ``docs/adr/0001-architecture-hybride-donnees-workflows.md``.
"""
