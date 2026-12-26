// ArogyaX Seeded Data Model (mirrors the 10-entity Prisma schema in the Project Outline)

(function () {
  // All 28 States + 8 Union Territories of India with major cities/towns
  window.INDIA_LOCATIONS = {
    "Andhra Pradesh": ["Visakhapatnam", "Vijayawada", "Guntur", "Nellore", "Kurnool", "Tirupati", "Rajahmundry", "Kakinada"],
    "Arunachal Pradesh": ["Itanagar", "Naharlagun", "Pasighat", "Tawang", "Ziro"],
    "Assam": ["Guwahati", "Silchar", "Dibrugarh", "Jorhat", "Nagaon", "Tezpur"],
    "Bihar": ["Patna", "Gaya", "Bhagalpur", "Muzaffarpur", "Darbhanga", "Purnia"],
    "Chhattisgarh": ["Raipur", "Bhilai", "Bilaspur", "Korba", "Durg", "Jagdalpur"],
    "Goa": ["Panaji", "Margao", "Vasco da Gama", "Mapusa", "Ponda"],
    "Gujarat": ["Ahmedabad", "Surat", "Vadodara", "Rajkot", "Bhavnagar", "Jamnagar", "Gandhinagar"],
    "Haryana": ["Gurugram", "Faridabad", "Panipat", "Ambala", "Hisar", "Karnal", "Rohtak"],
    "Himachal Pradesh": ["Shimla", "Dharamshala", "Mandi", "Solan", "Kullu", "Hamirpur"],
    "Jharkhand": ["Ranchi", "Jamshedpur", "Dhanbad", "Bokaro", "Hazaribagh", "Deoghar"],
    "Karnataka": ["Bengaluru", "Mysuru", "Hubballi", "Mangaluru", "Belagavi", "Kalaburagi", "Udupi"],
    "Kerala": ["Kochi", "Thiruvananthapuram", "Kozhikode", "Thrissur", "Kollam", "Kannur", "Kottayam"],
    "Madhya Pradesh": ["Bhopal", "Indore", "Jabalpur", "Gwalior", "Ujjain", "Sagar", "Rewa", "Satna"],
    "Maharashtra": ["Mumbai", "Pune", "Nagpur", "Nashik", "Thane", "Aurangabad", "Solapur", "Kolhapur"],
    "Manipur": ["Imphal", "Thoubal", "Bishnupur", "Churachandpur"],
    "Meghalaya": ["Shillong", "Tura", "Jowai", "Nongpoh"],
    "Mizoram": ["Aizawl", "Lunglei", "Champhai", "Serchhip"],
    "Nagaland": ["Kohima", "Dimapur", "Mokokchung", "Tuensang"],
    "Odisha": ["Bhubaneswar", "Cuttack", "Rourkela", "Puri", "Sambalpur", "Berhampur"],
    "Punjab": ["Ludhiana", "Amritsar", "Jalandhar", "Patiala", "Bathinda", "Mohali"],
    "Rajasthan": ["Jaipur", "Jodhpur", "Udaipur", "Kota", "Ajmer", "Bikaner", "Alwar"],
    "Sikkim": ["Gangtok", "Namchi", "Gyalshing", "Mangan"],
    "Tamil Nadu": ["Chennai", "Coimbatore", "Madurai", "Tiruchirappalli", "Salem", "Vellore", "Tirunelveli"],
    "Telangana": ["Hyderabad", "Warangal", "Nizamabad", "Karimnagar", "Khammam", "Secunderabad"],
    "Tripura": ["Agartala", "Udaipur", "Dharmanagar", "Kailashahar"],
    "Uttar Pradesh": ["Lucknow", "Kanpur", "Noida", "Ghaziabad", "Varanasi", "Agra", "Prayagraj", "Meerut"],
    "Uttarakhand": ["Dehradun", "Haridwar", "Haldwani", "Roorkee", "Rishikesh", "Nainital"],
    "West Bengal": ["Kolkata", "Howrah", "Siliguri", "Durgapur", "Asansol", "Kharagpur"],
    "Andaman and Nicobar Islands": ["Port Blair", "Diglipur", "Car Nicobar"],
    "Chandigarh": ["Chandigarh"],
    "Dadra and Nagar Haveli and Daman and Diu": ["Daman", "Diu", "Silvassa"],
    "Delhi": ["New Delhi", "Dwarka", "Rohini", "Saket", "Janakpuri", "Karol Bagh"],
    "Jammu and Kashmir": ["Srinagar", "Jammu", "Anantnag", "Baramulla", "Udhampur"],
    "Ladakh": ["Leh", "Kargil"],
    "Lakshadweep": ["Kavaratti", "Agatti", "Minicoy"],
    "Puducherry": ["Puducherry", "Karaikal", "Mahe", "Yanam"]
  };

  // Approximate city coordinates (latitude, longitude) for major Indian cities.
  // Used by the "Distance (Near Me)" browse filter. Cities not listed here have no distance.
  window.INDIA_CITY_COORDS = {
    "Bhopal": [23.26, 77.41], "Indore": [22.72, 75.86], "Mumbai": [19.08, 72.88], "Pune": [18.52, 73.86],
    "Nagpur": [21.15, 79.09], "Nashik": [19.99, 73.79], "Thane": [19.22, 72.98], "Aurangabad": [19.88, 75.34],
    "Solapur": [17.66, 75.91], "Kolhapur": [16.70, 74.24], "New Delhi": [28.61, 77.21], "Delhi": [28.70, 77.10],
    "Gurugram": [28.46, 77.03], "Faridabad": [28.41, 77.31], "Noida": [28.54, 77.39], "Ghaziabad": [28.67, 77.44],
    "Bengaluru": [12.97, 77.59], "Mysuru": [12.30, 76.64], "Mangaluru": [12.91, 74.86], "Hubballi": [15.36, 75.12],
    "Udupi": [13.34, 74.74], "Belagavi": [15.85, 74.50], "Kalaburagi": [17.33, 76.83], "Chennai": [13.08, 80.27],
    "Coimbatore": [11.02, 76.96], "Madurai": [9.93, 78.12], "Tiruchirappalli": [10.79, 78.70], "Salem": [11.66, 78.15],
    "Vellore": [12.92, 79.13], "Tirunelveli": [8.71, 77.76], "Hyderabad": [17.39, 78.49], "Warangal": [17.97, 79.59],
    "Nizamabad": [18.67, 78.09], "Karimnagar": [18.44, 79.13], "Khammam": [17.25, 80.15], "Secunderabad": [17.44, 78.50],
    "Kolkata": [22.57, 88.36], "Howrah": [22.59, 88.31], "Siliguri": [26.73, 88.40], "Durgapur": [23.52, 87.31],
    "Asansol": [23.68, 86.97], "Kharagpur": [22.35, 87.32], "Ahmedabad": [23.02, 72.57], "Surat": [21.17, 72.83],
    "Vadodara": [22.31, 73.18], "Rajkot": [22.30, 70.80], "Bhavnagar": [21.76, 72.15], "Jamnagar": [22.47, 70.06],
    "Gandhinagar": [23.22, 72.65], "Jaipur": [26.91, 75.79], "Jodhpur": [26.24, 73.02], "Udaipur": [24.58, 73.71],
    "Kota": [25.21, 75.86], "Ajmer": [26.45, 74.64], "Bikaner": [28.02, 73.31], "Alwar": [27.55, 76.63],
    "Lucknow": [26.85, 80.95], "Kanpur": [26.45, 80.33], "Varanasi": [25.32, 82.97], "Agra": [27.18, 78.01],
    "Prayagraj": [25.44, 81.85], "Meerut": [28.98, 77.71], "Patna": [25.59, 85.14], "Gaya": [24.79, 85.00],
    "Bhagalpur": [25.24, 87.00], "Muzaffarpur": [26.12, 85.39], "Ranchi": [23.34, 85.31], "Jamshedpur": [22.80, 86.20],
    "Dhanbad": [23.79, 86.43], "Bokaro": [23.67, 86.15], "Raipur": [21.25, 81.63], "Bhilai": [21.19, 81.35],
    "Bilaspur": [22.08, 82.15], "Bhubaneswar": [20.30, 85.82], "Cuttack": [20.46, 85.88], "Puri": [19.81, 85.83],
    "Rourkela": [22.26, 84.85], "Sambalpur": [21.47, 83.97], "Guwahati": [26.14, 91.74], "Silchar": [24.83, 92.80],
    "Dibrugarh": [27.47, 94.91], "Jorhat": [26.75, 94.20], "Imphal": [24.82, 93.94], "Shillong": [25.58, 91.89],
    "Aizawl": [23.73, 92.72], "Kohima": [25.67, 94.11], "Dimapur": [25.91, 93.73], "Agartala": [23.83, 91.28],
    "Gangtok": [27.34, 88.61], "Itanagar": [27.10, 93.62], "Kochi": [9.93, 76.27], "Thiruvananthapuram": [8.52, 76.94],
    "Kozhikode": [11.25, 75.78], "Thrissur": [10.53, 76.21], "Kollam": [8.88, 76.60], "Kannur": [11.87, 75.37],
    "Kottayam": [9.59, 76.52], "Chandigarh": [30.73, 76.78], "Mohali": [30.70, 76.72], "Ludhiana": [30.90, 75.86],
    "Amritsar": [31.63, 74.87], "Jalandhar": [31.33, 75.58], "Patiala": [30.34, 76.39], "Bathinda": [30.21, 74.95],
    "Dehradun": [30.32, 78.03], "Haridwar": [29.95, 78.16], "Rishikesh": [30.09, 78.27], "Haldwani": [29.22, 79.52],
    "Shimla": [31.10, 77.17], "Dharamshala": [32.22, 76.32], "Mandi": [31.71, 76.93], "Solan": [30.91, 77.10],
    "Srinagar": [34.08, 74.80], "Jammu": [32.73, 74.86], "Leh": [34.15, 77.58], "Panaji": [15.49, 73.83],
    "Margao": [15.28, 73.96], "Puducherry": [11.94, 79.83], "Port Blair": [11.62, 92.73],
    "Visakhapatnam": [17.69, 83.22], "Vijayawada": [16.51, 80.65], "Guntur": [16.31, 80.44], "Nellore": [14.44, 79.99],
    "Kurnool": [15.83, 78.04], "Tirupati": [13.63, 79.42], "Rajahmundry": [17.00, 81.80], "Kakinada": [16.99, 82.25]
  };

  function svgThumb(title, subtitle, accent, iconPath) {
    const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="640" height="400" viewBox="0 0 640 400">
      <defs>
        <linearGradient id="g" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stop-color="#f8fafc"/>
          <stop offset="100%" stop-color="${accent}22"/>
        </linearGradient>
      </defs>
      <rect width="640" height="400" fill="url(#g)"/>
      <circle cx="320" cy="168" r="76" fill="${accent}18" stroke="${accent}" stroke-width="3"/>
      <g transform="translate(284,132) scale(3)" fill="none" stroke="${accent}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
        ${iconPath}
      </g>
      <text x="320" y="292" text-anchor="middle" font-family="system-ui,Segoe UI,sans-serif" font-size="24" font-weight="700" fill="#0f172a">${title}</text>
      <text x="320" y="324" text-anchor="middle" font-family="system-ui,Segoe UI,sans-serif" font-size="16" fill="#475569">${subtitle}</text>
    </svg>`;
    return "data:image/svg+xml;utf8," + encodeURIComponent(svg);
  }

  const ICONS = {
    wheelchair: '<circle cx="9" cy="17" r="4"/><path d="M9 13V6a2 2 0 0 1 2-2h1"/><path d="M9 11h7l3 6"/><circle cx="19" cy="17" r="2"/>',
    walker: '<path d="M6 20V7a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2v13"/><path d="M6 12h12"/><circle cx="6" cy="20" r="1"/><circle cx="18" cy="20" r="1"/>',
    crutches: '<path d="M8 4h8"/><path d="M10 4l2 16"/><path d="M14 4l-2 16"/><path d="M9 11h6"/>',
    bed: '<path d="M3 17V9a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v8"/><path d="M3 13h18"/><path d="M6 10h4"/><path d="M3 17v3"/><path d="M21 17v3"/>',
    nebulizer: '<rect x="5" y="7" width="14" height="12" rx="2"/><path d="M9 7V4h6v3"/><circle cx="12" cy="13" r="2.5"/>',
    oxygen: '<rect x="8" y="6" width="8" height="15" rx="3"/><path d="M12 6V3"/><path d="M10 3h4"/><path d="M8 12h8"/>',
    mobility: '<circle cx="12" cy="12" r="7"/><path d="M12 8v8"/><path d="M8 12h8"/>',
    other: '<rect x="4" y="6" width="16" height="13" rx="2"/><path d="M12 9v7"/><path d="M8.5 12.5h7"/>'
  };

  window.AROGYAX_SEED = {
    categories: [
      { id: "cat-1", name: "Wheelchairs", slug: "wheelchairs", description: "Manual, folding, and transit wheelchairs for temporary or long-term mobility.", icon: "wheelchair" },
      { id: "cat-2", name: "Walkers & Walking Aids", slug: "walkers-walking-aids", description: "Foldable walkers, rollators, and quad walking sticks.", icon: "walker" },
      { id: "cat-3", name: "Crutches", slug: "crutches", description: "Underarm and elbow crutches in adjustable heights.", icon: "crutches" },
      { id: "cat-4", name: "Hospital Beds", slug: "hospital-beds", description: "Manual/semi-Fowler homecare beds with side rails and mattresses.", icon: "bed" },
      { id: "cat-5", name: "Nebulizers", slug: "nebulizers", description: "Compressor and mesh nebulizer units (reusable hardware only).", icon: "nebulizer" },
      { id: "cat-6", name: "Oxygen Equipment", slug: "oxygen-equipment", description: "Portable and stationary oxygen concentrators and cylinder stands.", icon: "oxygen" },
      { id: "cat-7", name: "Mobility Accessories", slug: "mobility-accessories", description: "Commode chairs, wheelchair cushions, ramps, and transfer boards.", icon: "mobility" },
      { id: "cat-8", name: "Other Medical Equipment", slug: "other-medical-equipment", description: "Suction machines, patient lifts, IV stands, and BP monitors.", icon: "other" }
    ],

    users: [
      {
        id: "u-rec-1",
        userId: "USR-BPL-1042",
        name: "Aarav Sharma",
        email: "aarav.sharma@example.in",
        mobile: "9826011223",
        password: "arogyax123",
        city: "Bhopal",
        state: "Madhya Pradesh",
        userType: "INDIVIDUAL",
        role: "USER",
        isVerified: true,
        isActive: true
      },
      {
        id: "u-sel-1",
        userId: "NGO-BPL-2081",
        name: "Sewa Care Foundation",
        email: "equipment@sewacare.org.in",
        mobile: "9826099881",
        password: "arogyax123",
        city: "Bhopal",
        state: "Madhya Pradesh",
        userType: "NGO",
        role: "USER",
        isVerified: true,
        isActive: true
      },
      {
        id: "u-sel-2",
        userId: "ORG-IND-3110",
        name: "Narmada Lifeline Clinic",
        email: "assets@narmadaclinic.in",
        mobile: "9893044551",
        password: "arogyax123",
        city: "Indore",
        state: "Madhya Pradesh",
        userType: "ORGANISATION",
        role: "USER",
        isVerified: true,
        isActive: true
      },
      {
        id: "u-sel-3",
        userId: "USR-BPL-4019",
        name: "Meera Deshmukh",
        email: "meera.d@example.in",
        mobile: "9425077889",
        password: "arogyax123",
        city: "Bhopal",
        state: "Madhya Pradesh",
        userType: "INDIVIDUAL",
        role: "USER",
        isVerified: false,
        isActive: true
      },
      {
        id: "u-adm-1",
        userId: "ADM-ARX-0001",
        name: "Dr. Ajeet Singh (Admin)",
        email: "admin@arogyax.in",
        mobile: "9000000001",
        password: "admin123",
        city: "Bhopal",
        state: "Madhya Pradesh",
        userType: "ORGANISATION",
        role: "ADMIN",
        isVerified: true,
        isActive: true
      }
    ],

    listings: [
      {
        id: "lst-101",
        sellerId: "u-sel-1",
        categoryId: "cat-1",
        title: "Karma Folding Transit Wheelchair (18-inch Seat)",
        description: "Lightweight aluminium frame folding wheelchair used for 5 weeks post-knee surgery. Brakes, footrests, and upholstery sanitized and inspected.",
        brand: "Karma Healthcare",
        condition: "LIKE_NEW",
        quantity: 1,
        price: 0,
        isFree: true,
        city: "Bhopal",
        state: "Madhya Pradesh",
        pickupOrDelivery: "PICKUP_OR_DELIVERY",
        status: "ACTIVE",
        rejectionReason: "",
        views: 142,
        createdAt: "2026-11-24T09:15:00Z",
        images: [
          { id: "img-101a", imageUrl: svgThumb("Folding Wheelchair", "Karma • Bhopal, MP", "#0f766e", ICONS.wheelchair), isCover: true },
          { id: "img-101b", imageUrl: svgThumb("Side Brakes & Footrest", "Sanitized Frame", "#0284c7", ICONS.wheelchair), isCover: false }
        ]
      },
      {
        id: "lst-102",
        sellerId: "u-sel-2",
        categoryId: "cat-6",
        title: "Philips EverFlo 5L Oxygen Concentrator",
        description: "Stationary 5 LPM continuous-flow oxygen concentrator. Serviced with clean intake filter and verified 93% purity reading. Hardware unit only.",
        brand: "Philips Respironics",
        condition: "GOOD",
        quantity: 1,
        price: 4500,
        isFree: false,
        city: "Indore",
        state: "Madhya Pradesh",
        pickupOrDelivery: "PICKUP",
        status: "ACTIVE",
        rejectionReason: "",
        views: 218,
        createdAt: "2026-11-23T14:20:00Z",
        images: [
          { id: "img-102a", imageUrl: svgThumb("5L Oxygen Concentrator", "Philips EverFlo • Indore", "#0284c7", ICONS.oxygen), isCover: true }
        ]
      },
      {
        id: "lst-103",
        sellerId: "u-sel-1",
        categoryId: "cat-4",
        title: "Semi-Fowler Manual Hospital Bed with Side Rails",
        description: "Single-crank manual hospital bed with detachable ABS head/foot boards, foldable side rails, and clean waterproof mattress cover.",
        brand: "Vissco",
        condition: "GOOD",
        quantity: 2,
        price: 2500,
        isFree: false,
        city: "Bhopal",
        state: "Madhya Pradesh",
        pickupOrDelivery: "PICKUP",
        status: "ACTIVE",
        rejectionReason: "",
        views: 175,
        createdAt: "2026-11-22T11:00:00Z",
        images: [
          { id: "img-103a", imageUrl: svgThumb("Semi-Fowler Hospital Bed", "Vissco • Bhopal, MP", "#0f766e", ICONS.bed), isCover: true }
        ]
      },
      {
        id: "lst-104",
        sellerId: "u-sel-3",
        categoryId: "cat-2",
        title: "Adjustable Aluminium Reciprocal Walker",
        description: "Height-adjustable lightweight walker with anti-slip rubber tips. Used for 3 weeks during ankle recovery.",
        brand: "Flamingo",
        condition: "LIKE_NEW",
        quantity: 1,
        price: 0,
        isFree: true,
        city: "Bhopal",
        state: "Madhya Pradesh",
        pickupOrDelivery: "PICKUP_OR_DELIVERY",
        status: "ACTIVE",
        rejectionReason: "",
        views: 89,
        createdAt: "2026-11-25T16:10:00Z",
        images: [
          { id: "img-104a", imageUrl: svgThumb("Aluminium Walker", "Flamingo • Free Donation", "#15803d", ICONS.walker), isCover: true }
        ]
      },
      {
        id: "lst-105",
        sellerId: "u-sel-2",
        categoryId: "cat-3",
        title: "Pair of Ergonomic Forearm Elbow Crutches",
        description: "Adjustable height forearm crutches (adults 5'2\" to 6'1\"). Cushioned cuffs and intact ferrules.",
        brand: "Tynor",
        condition: "NEW",
        quantity: 2,
        price: 400,
        isFree: false,
        city: "Indore",
        state: "Madhya Pradesh",
        pickupOrDelivery: "PICKUP_OR_DELIVERY",
        status: "ACTIVE",
        rejectionReason: "",
        views: 64,
        createdAt: "2026-11-26T08:30:00Z",
        images: [
          { id: "img-105a", imageUrl: svgThumb("Elbow Crutches (Pair)", "Tynor • Indore, MP", "#0f766e", ICONS.crutches), isCover: true }
        ]
      },
      {
        id: "lst-106",
        sellerId: "u-sel-1",
        categoryId: "cat-5",
        title: "Omron Compressor Nebulizer Machine (Hardware Only)",
        description: "Main compressor unit in working condition. Recipient should purchase a fresh personal mask/tubing kit for hygiene.",
        brand: "Omron",
        condition: "GOOD",
        quantity: 1,
        price: 0,
        isFree: true,
        city: "Bhopal",
        state: "Madhya Pradesh",
        pickupOrDelivery: "PICKUP",
        status: "ACTIVE",
        rejectionReason: "",
        views: 112,
        createdAt: "2026-11-20T12:45:00Z",
        images: [
          { id: "img-106a", imageUrl: svgThumb("Compressor Nebulizer", "Omron • Hardware Only", "#0284c7", ICONS.nebulizer), isCover: true }
        ]
      },
      {
        id: "lst-107",
        sellerId: "u-sel-3",
        categoryId: "cat-7",
        title: "Foldable Commode Chair with Backrest",
        description: "Powder-coated steel commode chair with removable bucket and rubberised armrests. Thoroughly cleaned.",
        brand: "Ramson",
        condition: "FAIR",
        quantity: 1,
        price: 350,
        isFree: false,
        city: "Bhopal",
        state: "Madhya Pradesh",
        pickupOrDelivery: "PICKUP",
        status: "ACTIVE",
        rejectionReason: "",
        views: 53,
        createdAt: "2026-11-19T18:00:00Z",
        images: [
          { id: "img-107a", imageUrl: svgThumb("Foldable Commode Chair", "Ramson • Bhopal, MP", "#0f766e", ICONS.mobility), isCover: true }
        ]
      },
      {
        id: "lst-108",
        sellerId: "u-sel-2",
        categoryId: "cat-8",
        title: "Stainless Steel Height-Adjustable IV Drip Stand",
        description: "5-caster mobile IV stand for home palliative care. Smooth wheel locks.",
        brand: "MedTech",
        condition: "GOOD",
        quantity: 3,
        price: 0,
        isFree: true,
        city: "Indore",
        state: "Madhya Pradesh",
        pickupOrDelivery: "PICKUP",
        status: "ACTIVE",
        rejectionReason: "",
        views: 71,
        createdAt: "2026-11-21T10:15:00Z",
        images: [
          { id: "img-108a", imageUrl: svgThumb("Mobile IV Drip Stand", "MedTech • Free Donation", "#15803d", ICONS.other), isCover: true }
        ]
      },
      {
        id: "lst-112",
        sellerId: "u-sel-1",
        categoryId: "cat-1",
        title: "Motorized Foldable Electric Wheelchair",
        description: "Joystick-controlled powered wheelchair with fresh 24V battery pack and removable armrests.",
        brand: "Ostrich Mobility",
        condition: "GOOD",
        quantity: 1,
        price: 9500,
        isFree: false,
        city: "Bengaluru",
        state: "Karnataka",
        pickupOrDelivery: "PICKUP_OR_DELIVERY",
        status: "ACTIVE",
        rejectionReason: "",
        views: 194,
        createdAt: "2026-11-27T09:00:00Z",
        images: [
          { id: "img-112a", imageUrl: svgThumb("Electric Wheelchair", "Bengaluru, Karnataka", "#0f766e", ICONS.wheelchair), isCover: true }
        ]
      },
      {
        id: "lst-113",
        sellerId: "u-sel-2",
        categoryId: "cat-6",
        title: "Portable 5L Pulse-Dose Oxygen Concentrator",
        description: "Lightweight travel oxygen concentrator with AC/DC charger and carry bag. Inspected & sanitized.",
        brand: "Inogen",
        condition: "LIKE_NEW",
        quantity: 1,
        price: 6000,
        isFree: false,
        city: "New Delhi",
        state: "Delhi",
        pickupOrDelivery: "PICKUP",
        status: "ACTIVE",
        rejectionReason: "",
        views: 163,
        createdAt: "2026-11-26T17:30:00Z",
        images: [
          { id: "img-113a", imageUrl: svgThumb("Portable Oxygen Unit", "New Delhi • Delhi", "#0284c7", ICONS.oxygen), isCover: true }
        ]
      },
      {
        id: "lst-114",
        sellerId: "u-sel-1",
        categoryId: "cat-4",
        title: "Five-Function ICU Homecare Bed with Air Mattress",
        description: "Electric backrest, knee-rest, and height-adjustable bed donated after recovery. Includes clean anti-bedsore mattress.",
        brand: "Paramount",
        condition: "LIKE_NEW",
        quantity: 1,
        price: 0,
        isFree: true,
        city: "Mumbai",
        state: "Maharashtra",
        pickupOrDelivery: "PICKUP",
        status: "ACTIVE",
        rejectionReason: "",
        views: 245,
        createdAt: "2026-11-27T12:15:00Z",
        images: [
          { id: "img-114a", imageUrl: svgThumb("Electric Homecare Bed", "Mumbai, Maharashtra", "#15803d", ICONS.bed), isCover: true }
        ]
      },
      {
        id: "lst-115",
        sellerId: "u-sel-2",
        categoryId: "cat-2",
        title: "Four-Wheel Rollator Walker with Seat & Basket",
        description: "Foldable senior rollator with hand-loop brakes, padded resting seat, and storage basket.",
        brand: "Vissco",
        condition: "GOOD",
        quantity: 1,
        price: 900,
        isFree: false,
        city: "Chennai",
        state: "Tamil Nadu",
        pickupOrDelivery: "PICKUP_OR_DELIVERY",
        status: "ACTIVE",
        rejectionReason: "",
        views: 88,
        createdAt: "2026-11-25T11:45:00Z",
        images: [
          { id: "img-115a", imageUrl: svgThumb("4-Wheel Rollator", "Chennai, Tamil Nadu", "#0f766e", ICONS.walker), isCover: true }
        ]
      },
      {
        id: "lst-116",
        sellerId: "u-sel-1",
        categoryId: "cat-5",
        title: "Ultrasonic Portable Mesh Nebulizer (Unit Only)",
        description: "Quiet USB/battery mesh nebulizer unit for pediatric and senior respiratory care. Hardware only.",
        brand: "Beurer",
        condition: "NEW",
        quantity: 2,
        price: 0,
        isFree: true,
        city: "Hyderabad",
        state: "Telangana",
        pickupOrDelivery: "PICKUP_OR_DELIVERY",
        status: "ACTIVE",
        rejectionReason: "",
        views: 97,
        createdAt: "2026-11-24T15:20:00Z",
        images: [
          { id: "img-116a", imageUrl: svgThumb("Mesh Nebulizer", "Hyderabad, Telangana", "#0284c7", ICONS.nebulizer), isCover: true }
        ]
      },
      {
        id: "lst-117",
        sellerId: "u-sel-2",
        categoryId: "cat-7",
        title: "Portable Folding Wheelchair Ramp (4 Feet)",
        description: "Anti-slip aluminium threshold and step ramp supporting up to 250 kg.",
        brand: "Karma",
        condition: "GOOD",
        quantity: 1,
        price: 1200,
        isFree: false,
        city: "Jaipur",
        state: "Rajasthan",
        pickupOrDelivery: "PICKUP",
        status: "ACTIVE",
        rejectionReason: "",
        views: 59,
        createdAt: "2026-11-23T08:10:00Z",
        images: [
          { id: "img-117a", imageUrl: svgThumb("Wheelchair Ramp", "Jaipur, Rajasthan", "#0f766e", ICONS.mobility), isCover: true }
        ]
      },
      {
        id: "lst-109",
        sellerId: "u-sel-1",
        categoryId: "cat-1",
        title: "Reclining High-Back Wheelchair with Elevating Leg Rests",
        description: "Heavy-duty reclining wheelchair suited for spinal or stroke recovery. Submitted for admin verification.",
        brand: "KosmoCare",
        condition: "LIKE_NEW",
        quantity: 1,
        price: 1800,
        isFree: false,
        city: "Bhopal",
        state: "Madhya Pradesh",
        pickupOrDelivery: "PICKUP_OR_DELIVERY",
        status: "PENDING",
        rejectionReason: "",
        views: 0,
        createdAt: "2026-11-28T07:40:00Z",
        images: [
          { id: "img-109a", imageUrl: svgThumb("Reclining Wheelchair", "Pending Admin Review", "#b45309", ICONS.wheelchair), isCover: true }
        ]
      },
      {
        id: "lst-110",
        sellerId: "u-sel-3",
        categoryId: "cat-8",
        title: "Digital Upper-Arm Blood Pressure Monitor",
        description: "Battery + adapter powered automatic BP monitor with standard adult cuff.",
        brand: "Dr. Morepen",
        condition: "GOOD",
        quantity: 1,
        price: 300,
        isFree: false,
        city: "Bhopal",
        state: "Madhya Pradesh",
        pickupOrDelivery: "PICKUP",
        status: "PENDING",
        rejectionReason: "",
        views: 0,
        createdAt: "2026-11-28T08:50:00Z",
        images: [
          { id: "img-110a", imageUrl: svgThumb("Digital BP Monitor", "Pending Admin Review", "#b45309", ICONS.other), isCover: true }
        ]
      },
      {
        id: "lst-111",
        sellerId: "u-sel-3",
        categoryId: "cat-6",
        title: "B-Type Oxygen Cylinder Valve & Unchecked Regulator",
        description: "Old brass regulator found in storage; pressure gauge needle appears stuck.",
        brand: "Generic",
        condition: "FAIR",
        quantity: 1,
        price: 0,
        isFree: true,
        city: "Bhopal",
        state: "Madhya Pradesh",
        pickupOrDelivery: "PICKUP",
        status: "REJECTED",
        rejectionReason: "Unverified pressure regulator with damaged gauge poses safety risk; please get hydro-tested or withdraw.",
        views: 4,
        createdAt: "2026-11-25T09:00:00Z",
        images: [
          { id: "img-111a", imageUrl: svgThumb("Oxygen Regulator", "Rejected — Safety Check", "#b91c1c", ICONS.oxygen), isCover: true }
        ]
      }
    ],

    requests: [
      {
        id: "req-201",
        listingId: "lst-101",
        requesterId: "u-rec-1",
        sellerId: "u-sel-1",
        message: "My grandfather is recovering from hip surgery in Arera Colony and needs a wheelchair for 6 weeks. Can pick up today.",
        status: "ACCEPTED",
        createdAt: "2026-11-26T10:30:00Z"
      },
      {
        id: "req-202",
        listingId: "lst-104",
        requesterId: "u-rec-1",
        sellerId: "u-sel-3",
        message: "Looking for a lightweight walker for short physiotherapy sessions at home.",
        status: "PENDING",
        createdAt: "2026-11-27T15:10:00Z"
      }
    ],

    conversations: [
      {
        id: "conv-301",
        listingId: "lst-101",
        participantA: "u-rec-1",
        participantB: "u-sel-1"
      }
    ],

    messages: [
      {
        id: "msg-401",
        conversationId: "conv-301",
        senderId: "u-rec-1",
        content: "Namaste! Thank you for accepting our request for the Karma folding wheelchair.",
        isRead: true,
        createdAt: "2026-11-26T11:05:00Z"
      },
      {
        id: "msg-402",
        conversationId: "conv-301",
        senderId: "u-sel-1",
        content: "You're welcome! Pickup is available between 10 AM and 5 PM near MP Nagar Zone-2. Please bring an ID for our NGO handover register.",
        isRead: false,
        createdAt: "2026-11-26T11:22:00Z"
      }
    ],

    wishlist: [
      { userId: "u-rec-1", listingId: "lst-102" },
      { userId: "u-rec-1", listingId: "lst-106" }
    ],

    reports: [
      {
        id: "rep-501",
        reporterId: "u-rec-1",
        reportedUserId: "u-sel-3",
        listingId: "lst-111",
        reason: "UNSAFE_EQUIPMENT",
        description: "The listing description mentions the pressure gauge needle is stuck on the oxygen regulator.",
        status: "RESOLVED",
        actionTaken: "Listing rejected and seller notified to obtain safety certification before listing pressure hardware.",
        createdAt: "2026-11-25T10:00:00Z"
      },
      {
        id: "rep-502",
        reporterId: "u-sel-1",
        reportedUserId: "u-sel-3",
        listingId: "lst-110",
        reason: "QUALITY_VERIFICATION",
        description: "Please verify cuff hygiene and calibration before publishing BP monitor.",
        status: "OPEN",
        actionTaken: "",
        createdAt: "2026-11-28T09:10:00Z"
      }
    ],

    notifications: [
      {
        id: "not-601",
        userId: "u-rec-1",
        type: "REQUEST_ACCEPTED",
        title: "Request Accepted",
        message: "Sewa Care Foundation accepted your request for Karma Folding Transit Wheelchair.",
        link: "requests",
        isRead: false,
        createdAt: "2026-11-26T11:00:00Z"
      },
      {
        id: "not-602",
        userId: "u-sel-1",
        type: "NEW_MESSAGE",
        title: "New Message",
        message: "Aarav Sharma sent a message regarding Karma Folding Transit Wheelchair.",
        link: "messages",
        isRead: false,
        createdAt: "2026-11-26T11:05:00Z"
      },
      {
        id: "not-603",
        userId: "u-adm-1",
        type: "MODERATION_QUEUE",
        title: "2 Pending Listings Awaiting Review",
        message: "Reclining High-Back Wheelchair and Digital BP Monitor are queued for pre-publication approval.",
        link: "moderation",
        isRead: false,
        createdAt: "2026-11-28T08:50:00Z"
      }
    ],

    svgThumb,
    ICONS
  };
})();
