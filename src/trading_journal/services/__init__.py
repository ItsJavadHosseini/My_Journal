"""Application services.

Services own the business rules: state transitions, derived financial
values, and the mapping between validated API input and persisted rows.
Routes stay thin and never compute analytics themselves.
"""
