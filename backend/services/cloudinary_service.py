import cloudinary
import cloudinary.uploader
from config import Config


def is_cloudinary_configured() -> bool:
    return bool(
        Config.CLOUDINARY_CLOUD_NAME
        and Config.CLOUDINARY_API_KEY
        and Config.CLOUDINARY_API_SECRET
    )


def upload_product_image(file_storage, folder: str = "southmoon/hotwheels") -> dict:
    if not is_cloudinary_configured():
        raise RuntimeError("Cloudinary credentials are not configured.")
    cloudinary.config(
        cloud_name=Config.CLOUDINARY_CLOUD_NAME,
        api_key=Config.CLOUDINARY_API_KEY,
        api_secret=Config.CLOUDINARY_API_SECRET,
        secure=True,
    )
    result = cloudinary.uploader.upload(
        file_storage,
        folder=folder,
        resource_type="image",
        transformation=[{"width": 1200, "height": 900, "crop": "limit", "quality": "auto"}],
    )
    return {
        "url": result.get("secure_url"),
        "public_id": result.get("public_id"),
    }
