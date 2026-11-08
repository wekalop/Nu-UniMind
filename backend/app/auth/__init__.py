"""Auth module. Owner: Hassan.

`POST /auth/login`, JWT issue and verification, and the own-record rule: the student id always
comes from the verified token, so a student can only access their own record.
"""
