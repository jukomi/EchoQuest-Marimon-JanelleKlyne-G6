import os
import re
from django.core.exceptions import ValidationError

MAX_IMAGE_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB (BR-15)
ALLOWED_IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png'}
ALLOWED_PIL_FORMATS = {'JPEG', 'PNG'}


class LetterAndNumberValidator:
    """BR-02: Password must contain at least one letter and one number."""

    def validate(self, password, user=None):
        if not re.search(r'[A-Za-z]', password) or not re.search(r'\d', password):
            raise ValidationError(
                'Password must contain at least one letter and one number.',
                code='password_no_letter_number',
            )

    def get_help_text(self):
        return 'Your password must contain at least one letter and one number.'


def validate_jpg_png_image(image):
    """BR-15: Uploaded image must be JPG or PNG and no larger than 5 MB."""
    if not image:
        return image

    if image.size > MAX_IMAGE_SIZE_BYTES:
        raise ValidationError('Image file size must be 5 MB or less.')

    ext = os.path.splitext(getattr(image, 'name', ''))[1].lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise ValidationError('Only JPG and PNG images are allowed.')

    # Inspect actual Pillow format when available (UploadedFile with image attr)
    pil_image = getattr(image, 'image', None)
    if pil_image is not None:
        img_format = (getattr(pil_image, 'format', '') or '').upper()
        if img_format not in ALLOWED_PIL_FORMATS:
            raise ValidationError('Only valid JPG and PNG images are allowed.')

    return image
