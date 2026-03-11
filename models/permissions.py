from extensions import db


class Permission(db.Model):
    __tablename__ = "permissions"

    id = db.Column(db.Integer, primary_key=True)

    # كود الصلاحية (مثل PRODUCT_VIEW)
    code = db.Column(db.String(255), unique=True, nullable=False)

    # وصف الصلاحية (يظهر في لوحة التحكم)
    description = db.Column(db.String(255), nullable=True)

    def __repr__(self):
        return f"<Permission {self.code}>"

    @staticmethod
    def get_or_create(code, description=None):
        """
        دالة مساعدة لإنشاء الصلاحيات تلقائيًا إذا لم تكن موجودة.
        تستخدم لاحقًا في سكربت التهيئة.
        """
        perm = Permission.query.filter_by(code=code).first()
        if not perm:
            perm = Permission(code=code, description=description)
            db.session.add(perm)
            db.session.commit()
        return perm