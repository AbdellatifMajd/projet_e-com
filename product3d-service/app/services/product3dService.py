from os import remove
from pathlib import Path
import subprocess
import requests
from PIL import Image, ImageOps
from rembg import remove, new_session
from scipy import sparse
import trimesh
from trimesh.visual.color import ColorVisuals
from scipy.spatial import cKDTree

class Product3dService: 

    
    def process(self, job_id, product_id, photos, progress_callback=None):
        def report(progress):
            if progress_callback:
                progress_callback(progress)

        if not photos:
            raise ValueError("No photos were provided")

        job_folder = Path("storage") / "jobs" / f"{product_id}_{job_id}"
        job_folder.mkdir(parents=True, exist_ok=True)
        downloaded_photos = []

        for index, photo_url in enumerate(photos, start=1):
            if not photo_url:
                raise ValueError(f"Photo #{index} is empty.")
            try:
                response = requests.get(photo_url, timeout=30)
                response.raise_for_status()
            except requests.RequestException as e:
                raise RuntimeError(f"Unable to retrieve photo #{index}: {e}")

            photo_path = job_folder / f"photo_{index}.jpg"
            photo_path.write_bytes(response.content)
            downloaded_photos.append(str(photo_path))

        report(10)
        prepared_images = self.prepare_images(job_folder)
        report(25)
        background_remove_images = self.remove_background(job_folder / "prepared")
        report(45)
        reconstruction = self.run_reconstruct(job_folder / "background_removed")
        report(70)
        mesh_path = self.run_mesh(reconstruction)
        report(90)
        glb_path = self.export_glb(Path(mesh_path["mesh_path"]), Path(mesh_path["colored_points_path"]))
        report(100)

        return {
            "job_id": job_id,
            "product_id": product_id,
            "status": "done",
            "photos": downloaded_photos,
            "prepared_images": prepared_images,
            "background_remove_images": background_remove_images,
            "reconstruction": reconstruction,
            "mesh_path": mesh_path,
            "glb_path": glb_path,
            "workspace": str(job_folder),
        }
    
    

    def prepare_images(self, work_dir: Path, max_size: int = 1600):
        prepared_dir = work_dir / "prepared"
        prepared_dir.mkdir(parents=True, exist_ok=True)
        prepared_images = []

        source_images = sorted(work_dir.glob("photo_*.*"))
        if not source_images:
            raise ValueError("No downloaded images found in workspace")

        for index, image_path in enumerate(source_images, start=1):
            try:
                with Image.open(image_path) as img:
                    transposed = ImageOps.exif_transpose(img)
                    image = transposed if transposed is not None else img

                    if image.mode != "RGB":
                        image = image.convert("RGB")

                    # Redimensionne pour que la plus grande dimension soit max_size,
                    # en conservant le ratio — garantit des images cohérentes en entrée de COLMAP
                    image.thumbnail((max_size, max_size), Image.Resampling.LANCZOS)

                    output_path = prepared_dir / f"image_{index:03d}.webp"
                    image.save(output_path, format="WEBP", quality=95, method=6)
                    prepared_images.append(str(output_path))
            except Exception as e:
                raise ValueError(f"Unable to prepare image {image_path.name}: {e}")

        return prepared_images
    
    def remove_background(self, prepared_dir: Path) -> list[str]:
        """
            Supprime l'arrière-plan des images préparées à l'aide de l'IA (rembg).

            Entrée :
                prepared/ (fichiers image_*.webp normalisés)

            Sortie :
                background_remove/ (fichiers image_*.png avec canal alpha transparent)
        """
        # 1. Préparation du répertoire de destination pour les masques/PNG
        output_dir = prepared_dir.parent / "background_removed"
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # 2. Récupération ordonnée des images d'entrée produites par l'étape précédente
        source_images = sorted(prepared_dir.glob("image_*.webp"))
        if not source_images:
            raise ValueError("No prepared images found in workspace.")

        output_images=[]
        session = new_session("isnet-general-use")

        for image_path in source_images:
            try:
                output_path = output_dir / f"{image_path.stem}.png"
                with Image.open(image_path) as input_img:
                    input_img = input_img.convert("RGB")            
                    output_img = remove(input_img, session=session, alpha_matting=True, alpha_matting_foreground_threshold=270, alpha_matting_background_threshold=20, alpha_matting_erode_size=11)
                if isinstance(output_img, Image.Image):
                    output_img.save(output_path, format="PNG")
                else:
                    raise ValueError(f"Unexpected return type from rembg for {image_path.name}")
                output_images.append(str(output_path))

            except Exception as e:
                raise RuntimeError(f"Unable to remove background from {image_path.name}: {e}")

        return output_images


    def run_reconstruct(self, images_dir: Path):
        """
            Lance la reconstruction 3D (Structure-from-Motion) avec COLMAP
            à partir des images dont l'arrière-plan a été supprimé.

            - Extraction des features (SIFT)
            - Mise en correspondance des images entre elles
            - Reconstruction sparse (nuage de points + poses caméra)
        """
        images_dir = Path(images_dir)
        if not images_dir.exists(): 
            raise ValueError(f"No image found in {images_dir}")

        workspace = images_dir.parent / "colmap" 
        database_path = workspace / "database.db"
        sparse_dir = workspace / "sparse" 
        workspace.mkdir(parents=True, exist_ok=True)
        sparse_dir.mkdir(parents=True, exist_ok=True) 
        steps = [
            [
                "colmap", "feature_extractor",
                "--database_path", str(database_path),
                "--image_path", str(images_dir),
            ],
            [
                "colmap", "exhaustive_matcher",
                "--database_path", str(database_path),
            ],
            [
                "colmap", "mapper",
                "--database_path", str(database_path),
                "--image_path", str(images_dir),
                "--output_path", str(sparse_dir),
            ],
        ]
        for command in steps: 
            try: 
                subprocess.run(command, check=True, capture_output=True, text=True, timeout=600)

            except subprocess.CalledProcessError as e:
                raise RuntimeError(f"COLMAP step '{command[1]}' failed: {e.stderr.strip()}")
            except subprocess.TimeoutExpired:
                raise RuntimeError(f"COLMAP step '{command[1]}' timed out.")

        models = sorted(p for p in sparse_dir.iterdir() if p.is_dir())
        if not models : 
            raise RuntimeError("COLMAP reconstruction produced no model — check image overlap and quality.")
        return {
            "database_path": str(database_path),
            "sparse_model_path": str(models[0]),
            'images_dir': str(images_dir)
            }

    def run_mesh(self, reconstruction: dict) -> dict:
        sparse_model_path = Path(reconstruction["sparse_model_path"])
        images_dir = Path(reconstruction["images_dir"])
        workspace = sparse_model_path.parent.parent

        colored_model_path = workspace / "sparse_colored"
        colored_model_path.mkdir(parents=True, exist_ok=True)
        colored_points_path = workspace / "points_colored.ply"
        mesh_path = workspace / "mesh.ply"

        # 1. Colorisation du modèle sparse
        try:
            subprocess.run(
                ["colmap", "color_extractor",
                "--image_path", str(images_dir),
                "--input_path", str(sparse_model_path),
                "--output_path", str(colored_model_path)],
                check=True, capture_output=True, text=True, timeout=300,
            )
        except subprocess.CalledProcessError as e:
            raise RuntimeError(f"COLMAP step 'color_extractor' failed: {e.stderr.strip()}")

        # 2. Export du nuage colorisé en .ply (nécessaire pour le transfert de couleur au mesh)
        try:
            subprocess.run(
                ["colmap", "model_converter",
                "--input_path", str(colored_model_path),
                "--output_path", str(colored_points_path),
                "--output_type", "PLY"],
                check=True, capture_output=True, text=True, timeout=120,
            )
        except subprocess.CalledProcessError as e:
            raise RuntimeError(f"COLMAP step 'model_converter' failed: {e.stderr.strip()}")

        # 3. Meshing (sans couleur)
        try:
            subprocess.run(
                ["colmap", "delaunay_mesher",
                "--input_path", str(colored_model_path),
                "--output_path", str(mesh_path),
                "--input_type", "sparse",
                "--DelaunayMeshing.quality_regularization", '5'],
                check=True, capture_output=True, text=True, timeout=600,
                
            )
        except subprocess.CalledProcessError as e:
            raise RuntimeError(f"COLMAP step 'delaunay_mesher' failed: {e.stderr.strip()}")

        if not mesh_path.exists():
            raise RuntimeError("delaunay_mesher did not produce a mesh file.")

        return {
            "mesh_path": str(mesh_path),
            "colored_points_path": str(colored_points_path),
        }
        
    def export_glb(self, mesh_path: Path, colored_points_path: Path) -> str:
        mesh = trimesh.load(str(mesh_path), process=False)
        colored_pc = trimesh.load(str(colored_points_path))

        if not isinstance(mesh, trimesh.Trimesh):
            raise RuntimeError(f"Expected a Trimesh mesh, got {type(mesh).__name__}")
        if not isinstance(colored_pc, trimesh.PointCloud):
            raise RuntimeError(f"Expected a point cloud, got {type(colored_pc).__name__}")

        # Lissage Laplacian/Taubin — atténue les facettes dures sans trop déformer la forme
        trimesh.smoothing.filter_taubin(mesh, lamb=0.5, nu=-0.53, iterations=10)

        tree = cKDTree(colored_pc.vertices)
        _, indices = tree.query(mesh.vertices)
        vertex_colors = colored_pc.colors[indices]

        mesh.visual = ColorVisuals(mesh, vertex_colors=vertex_colors)

        glb_path = mesh_path.with_suffix(".glb")
        mesh.export(str(glb_path))
        return str(glb_path)