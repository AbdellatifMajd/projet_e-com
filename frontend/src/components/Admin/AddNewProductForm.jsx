import {
  Button,
  Dialog,
  DialogContent,
  DialogTitle,
  IconButton,
} from "@mui/material";
import CloseIcon from "@mui/icons-material/Close";
import React, { useEffect, useState } from "react";
import ProductImageUpload from "./ProductImageUpload";
import { useDispatch, useSelector } from "react-redux";

import Product3DUploader from "./Product3dUploader";
import SaveProduct from "./SaveProduct";

const initialState = {
  image: "",
  title: "",
  description: "",
  price: 0,
  discount: 0,
  totalStock: 0,
};

function AddNewProductForm({
  open,
  onClose,
  currentEditedId,
  setCurrentEditedId,
}) {
  const dispatch = useDispatch();
  const [imageFile, setImageFile] = useState(null);
  const [savedProductId, setSavedProduct] = useState(null);


  const { imageLoading, productList } = useSelector(
    (state) => state.adminProduct,
  );

  const [formData, setFormData] = useState(initialState);

  // Photos destinées à la génération 3D
  const [photos3D, setPhotos3D] = useState([]);

  // Étape courante
  const [show3dUploader, setShow3dUploader] = useState(false);

  useEffect(() => {
    if (currentEditedId !== null) {
      const productToEdit = productList.find((p) => p.id === currentEditedId);

      if (productToEdit) {
        setFormData({
          title: productToEdit.title,
          description: productToEdit.description,
          price: productToEdit.price,
          discount: productToEdit.salePrice,
          totalStock: productToEdit.totalStock,
          image: productToEdit.imageUrl
        });
      }
    } else {
      setFormData(initialState);
    }
  }, [currentEditedId, productList]);

  const handleClose = () => {
    setFormData(initialState);
    setImageFile(null);
    setPhotos3D([]);
    setShow3dUploader(false);

    if (setCurrentEditedId) {
      setCurrentEditedId(null);
    }
    onClose();
  };

  return (
    <Dialog open={open} onClose={handleClose} fullWidth maxWidth="sm">
      <DialogTitle
        sx={{
          display: "flex",
          justifyContent: "flex-end",
          alignItems: "center",
        }}
      >
        <IconButton size="small" onClick={handleClose}>
          <CloseIcon fontSize="small" />
        </IconButton>
      </DialogTitle>

      <DialogContent
        sx={{
          display: "flex",
          flexDirection: "column",
          gap: 3,
          pt: 1,
        }}
      >
        { !show3dUploader ? (
          <>
            {/* =========================
                ÉTAPE 1
                Informations du produit
            ========================= */}

            <ProductImageUpload
              imageFile={imageFile}
              setImageFile={setImageFile}
              setFormData={setFormData}
            />

            <SaveProduct
              formData={formData}
              setFormData={setFormData}
              currentEditedId={currentEditedId}
              setCurrentEditedId={setCurrentEditedId}
              imageFile={imageFile}
              imageLoading={imageLoading}
              onClose={onClose}
              setShow3dUploader={setShow3dUploader}
              setSavedProduct={setSavedProduct}
            />
          </>
        ) : (
          <Product3DUploader formData={formData}/>
        )}
      </DialogContent>
    </Dialog>
  );
}

export default AddNewProductForm;
