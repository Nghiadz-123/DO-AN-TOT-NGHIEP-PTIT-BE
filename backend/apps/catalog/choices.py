from django.db import models


class JobType(models.TextChoices):
    FULL_TIME = 'full_time', 'Toàn thời gian'
    PART_TIME = 'part_time', 'Bán thời gian'
    INTERNSHIP = 'internship', 'Thực tập'
    CONTRACT = 'contract', 'Hợp đồng'
    FREELANCE = 'freelance', 'Freelance'


class WorkMode(models.TextChoices):
    ONSITE = 'onsite', 'Tại văn phòng'
    REMOTE = 'remote', 'Từ xa'
    HYBRID = 'hybrid', 'Linh hoạt (hybrid)'


class JobLevel(models.TextChoices):
    INTERN = 'intern', 'Thực tập sinh'
    FRESHER = 'fresher', 'Mới tốt nghiệp'
    STAFF = 'staff', 'Nhân viên'
    SUPERVISOR = 'supervisor', 'Trưởng nhóm / Giám sát'
    MANAGER = 'manager', 'Trưởng / Phó phòng'
    DIRECTOR = 'director', 'Giám đốc / Cấp cao'
